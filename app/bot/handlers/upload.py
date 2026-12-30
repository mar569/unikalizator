from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from app.bot.db import run_db
from app.bot.telegram_ui import safe_edit_text
from app.bot.keyboards.common import (
    confirm_job_kb,
    main_menu_kb,
    processing_strength_kb,
    variants_kb,
)
from app.schemas.processing_profile import DEFAULT_PROCESSING_PROFILE
from app.bot.states import CreateVideoStates
from app.core.config import get_settings
from app.database.repositories import UserRepository
from app.schemas.processing_profile import PROFILE_LABELS, ProcessingProfile
from app.services.job_service import JobService
from app.services.telegram_download import download_telegram_file
from app.services.storage_service import StorageService
from app.services.template_service import TemplateService
from app.services.video_service import VideoService

logger = logging.getLogger(__name__)

router = Router(name="upload")


def _size_mb(size: int) -> str:
    if size <= 0:
        return "?"
    return f"{size / (1024 * 1024):.1f}"


def _job_summary(data: dict) -> str:
    profile = data.get("processing_profile")
    if profile:
        try:
            label = PROFILE_LABELS[ProcessingProfile(profile)]
        except (KeyError, ValueError):
            label = profile
        mode_line = f"• Уникализация: {label}"
    else:
        mode_line = f"• Шаблон (Advanced): {data.get('template_name', '—')}"
    count = data.get("variants_count", get_settings().default_variants_count)
    return (
        "Готово к уникализации:\n"
        f"• Файл: {data.get('source_filename')}\n"
        f"{mode_line}\n"
        f"• Готовых файлов: {count}\n\n"
        "Исходник остаётся на сервере — после просмотра можно переуникализировать в «Истории»."
    )


async def _show_confirm(message_or_cb, state: FSMContext, *, edit: bool) -> None:
    data = await state.get_data()
    await state.set_state(CreateVideoStates.confirm)
    text = _job_summary(data)
    kb = confirm_job_kb()
    if edit and hasattr(message_or_cb, "message"):
        await message_or_cb.message.edit_text(text, reply_markup=kb)
    elif hasattr(message_or_cb, "answer"):
        await message_or_cb.answer(text, reply_markup=kb)
    else:
        await message_or_cb.edit_text(text, reply_markup=kb)


@router.callback_query(F.data == "menu:create")
async def start_create(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(CreateVideoStates.waiting_video)
    await safe_edit_text(
        callback.message,
        "Отправьте готовый вертикальный MP4 из CapCut (как видео или документ).",
        reply_markup=main_menu_kb(),
    )
    await callback.answer()


@router.message(CreateVideoStates.waiting_video, F.video | F.document)
async def receive_video(message: Message, state: FSMContext) -> None:
    settings = get_settings()
    storage = StorageService()

    if message.video:
        file_id = message.video.file_id
        filename = f"{message.video.file_unique_id}.mp4"
        size = message.video.file_size or 0
    elif message.document:
        if message.document.mime_type and "video" not in message.document.mime_type:
            await message.answer("Пришлите видеофайл (MP4).")
            return
        file_id = message.document.file_id
        filename = message.document.file_name or f"{message.document.file_unique_id}.mp4"
        size = message.document.file_size or 0
    else:
        return

    if size > settings.max_video_size_bytes:
        await message.answer(f"Файл слишком большой. Лимит сервера: {settings.max_video_size_mb} MB.")
        return

    download_limit = settings.effective_bot_download_max_bytes
    if size > download_limit:
        if settings.telegram_api_base_url:
            limit_note = f"лимит сервера {settings.max_video_size_mb} MB"
        else:
            limit_note = (
                f"Telegram Bot API не даёт боту скачать больше "
                f"{settings.telegram_bot_download_max_mb} MB"
            )
        await message.answer(
            f"Файл {_size_mb(size)} MB — слишком большой для приёма ({limit_note}).\n\n"
            "Варианты:\n"
            "• в CapCut экспорт ниже битрейта / короче ролик (обычно до ~18–20 MB);\n"
            "• отправьте как «сжатое видео», не исходник 100+ MB;\n"
            "• включите Local Bot API на VPS (см. docs/TELEGRAM_LARGE_FILES.md)."
        )
        return

    data = await state.get_data()
    if data.get("upload_in_progress"):
        await message.answer("Уже идёт загрузка файла — дождитесь окончания.")
        return

    destination = storage.input_path_for_user(message.from_user.id, filename)
    await state.update_data(upload_in_progress=True)
    progress = await message.answer(
        f"⏳ Скачиваю {_size_mb(size)} MB. Это может занять несколько минут — "
        f"бот остаётся на связи (/start и меню работают)."
    )
    asyncio.create_task(
        _finish_video_upload(
            message=message,
            state=state,
            file_id=file_id,
            filename=filename,
            destination=destination,
            progress_message_id=progress.message_id,
        )
    )


async def _finish_video_upload(
    *,
    message: Message,
    state: FSMContext,
    file_id: str,
    filename: str,
    destination: Path,
    progress_message_id: int,
) -> None:
    settings = get_settings()
    try:
        await download_telegram_file(message.bot, file_id, destination)

        def validate(session):
            VideoService(session).validate_source_file(destination)

        await run_db(validate)

        def load_user(session):
            user = UserRepository(session).get_or_create(
                message.from_user.id,
                message.from_user.username,
            )
            return user.id

        user_id = await run_db(load_user)
        await state.update_data(
            source_path=str(destination),
            source_filename=Path(filename).name,
            user_id=user_id,
            variants_count=settings.default_variants_count,
            template_id=None,
            template_name=None,
            processing_profile=DEFAULT_PROCESSING_PROFILE.value,
            job_submitting=False,
            upload_in_progress=False,
        )
        await state.set_state(CreateVideoStates.confirm)
        try:
            await message.bot.delete_message(message.chat.id, progress_message_id)
        except Exception:
            pass
        data = await state.get_data()
        await message.answer(_job_summary(data), reply_markup=confirm_job_kb())
    except Exception as exc:
        logger.exception("video upload failed for user %s", message.from_user.id)
        destination.unlink(missing_ok=True)
        await state.update_data(upload_in_progress=False)
        user_message = f"Не удалось принять файл: {exc}"
        if "Local Bot API" in str(exc) or "TELEGRAM_API_BASE_URL" in str(exc):
            user_message += (
                "\n\nПроверьте: контейнеры bot и telegram-bot-api запущены, "
                "у bot смонтирован volume telegram_bot_api_data (ro), "
                "telegram-bot-api с entrypoint scripts/telegram-bot-api-entrypoint.sh (uid 1000)."
            )
        try:
            await message.bot.edit_message_text(
                chat_id=message.chat.id,
                message_id=progress_message_id,
                text=user_message,
                parse_mode=None,
            )
        except Exception:
            await message.answer(user_message, parse_mode=None)


@router.message(F.video | F.document)
async def video_without_upload_flow(message: Message, state: FSMContext) -> None:
    """Видео вне шага «Создать видео» — иначе Telegram молча игнорирует."""
    if message.document and message.document.mime_type and "video" not in message.document.mime_type:
        return
    if await state.get_state() == CreateVideoStates.waiting_video.state:
        return
    await message.answer(
        "Чтобы обработать видео, нажмите «🎬 Создать видео» в меню (/start), "
        "затем отправьте MP4.\n\n"
        f"До {get_settings().max_video_size_mb} MB при Local Bot API на сервере.",
        reply_markup=main_menu_kb(),
    )


@router.callback_query(CreateVideoStates.confirm, F.data == "job:strength")
async def change_strength_from_confirm(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(CreateVideoStates.choose_profile)
    await callback.message.edit_text(
        "Сила уникализации (один и тот же движок, разная интенсивность):",
        reply_markup=processing_strength_kb(),
    )
    await callback.answer()


@router.callback_query(F.data == "job:back_confirm")
async def back_to_confirm(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    if not data.get("source_path"):
        await callback.answer("Нет активной загрузки", show_alert=True)
        return
    await _show_confirm(callback, state, edit=True)
    await callback.answer()


@router.callback_query(CreateVideoStates.choose_profile, F.data.startswith("profile:"))
async def pick_profile(callback: CallbackQuery, state: FSMContext) -> None:
    choice = callback.data.split(":")[-1]
    settings = get_settings()

    if choice == "custom":
        data = await state.get_data()
        user_id = data.get("user_id")

        def load_templates(session):
            return TemplateService(session).list_templates(user_id)

        templates = await run_db(load_templates)
        if not templates:
            await callback.answer("Нет сохранённых шаблонов", show_alert=True)
            return
        await state.update_data(processing_profile=None)
        await state.set_state(CreateVideoStates.choose_template)
        await callback.message.edit_text(
            "Выберите свой шаблон:",
            reply_markup=_job_templates_kb(templates),
        )
        await callback.answer()
        return

    try:
        profile = ProcessingProfile(choice)
    except ValueError:
        await callback.answer("Неизвестный профиль", show_alert=True)
        return

    await state.update_data(
        processing_profile=profile.value,
        template_id=None,
        template_name=None,
        variants_count=settings.default_variants_count,
    )
    await _show_confirm(callback, state, edit=True)
    await callback.answer()


def _job_templates_kb(templates) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=t.name, callback_data=f"jobtpl:{t.id}")]
        for t in templates
    ]
    rows.append([InlineKeyboardButton(text="◀️ Отмена", callback_data="menu:main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


@router.callback_query(CreateVideoStates.choose_template, F.data.startswith("jobtpl:"))
async def pick_template_for_job(callback: CallbackQuery, state: FSMContext) -> None:
    template_id = int(callback.data.split(":")[-1])
    data = await state.get_data()
    user_id = data.get("user_id")
    settings = get_settings()

    def verify(session):
        tpl = TemplateService(session).get_template(user_id, template_id)
        if not tpl:
            return None
        return tpl.name

    name = await run_db(verify)
    if not name:
        await callback.answer("Шаблон не найден", show_alert=True)
        return

    await state.update_data(
        template_id=template_id,
        template_name=name,
        processing_profile=None,
        variants_count=settings.default_variants_count,
    )
    await _show_confirm(callback, state, edit=True)
    await callback.answer()


@router.callback_query(CreateVideoStates.confirm, F.data == "job:variants")
async def change_variants_from_confirm(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(CreateVideoStates.choose_variants)
    await callback.message.edit_text(
        "Сколько файлов на выходе (1–5)?\nПо умолчанию — 1.",
        reply_markup=variants_kb(),
    )
    await callback.answer()


@router.callback_query(CreateVideoStates.choose_variants, F.data.startswith("variants:"))
async def pick_variants(callback: CallbackQuery, state: FSMContext) -> None:
    count = int(callback.data.split(":")[-1])
    await state.update_data(variants_count=count)
    await _show_confirm(callback, state, edit=True)
    await callback.answer()


@router.callback_query(CreateVideoStates.confirm, F.data == "job:confirm")
async def confirm_job(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    if data.get("job_submitting"):
        await callback.answer("Задача уже создаётся…", show_alert=True)
        return
    await state.update_data(job_submitting=True)

    def enqueue(session):
        job_service = JobService(session)
        job = job_service.create_and_enqueue(
            user_id=data["user_id"],
            telegram_id=callback.from_user.id,
            template_id=data.get("template_id"),
            processing_profile=data.get("processing_profile"),
            source_path=data["source_path"],
            source_filename=data["source_filename"],
            variants_count=data["variants_count"],
        )
        return job.id

    try:
        job_id = await run_db(enqueue)
    except Exception as exc:
        await state.update_data(job_submitting=False)
        await callback.answer(f"Ошибка: {exc}", show_alert=True)
        return

    await state.clear()
    await callback.message.edit_text(
        f"⏳ Задача #{job_id} поставлена в очередь.\n"
        f"Вариантов: {data['variants_count']}. Статус — в «Истории».\n"
        "По завершении видео придут в этот чат.",
        reply_markup=main_menu_kb(),
    )
    await callback.answer()