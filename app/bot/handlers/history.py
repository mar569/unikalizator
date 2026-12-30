from __future__ import annotations

from datetime import datetime, timezone

from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from app.bot.db import run_db
from app.bot.keyboards.common import back_to_menu_kb, history_rerender_strength_kb
from app.schemas.processing_profile import PROFILE_LABELS, ProcessingProfile
from app.database.models import JobStatusEnum, OutputFileStatus
from app.database.repositories import UserRepository
from app.services.job_service import JobService
from app.services.notify_service import resend_variant

router = Router(name="history")


def _job_mode_label(job) -> str:
    if job.processing_profile:
        return job.processing_profile.upper()
    if job.template:
        return job.template.name
    return "—"


@router.callback_query(F.data == "menu:history")
async def show_history(callback: CallbackQuery) -> None:
    def load(session):
        user = UserRepository(session).get_or_create(
            callback.from_user.id,
            callback.from_user.username,
        )
        return JobService(session).list_history(user.id)

    jobs = await run_db(load)
    if not jobs:
        await callback.message.edit_text("История пуста.", reply_markup=back_to_menu_kb())
        await callback.answer()
        return

    lines = []
    buttons = []
    now = datetime.now(timezone.utc)
    for job in jobs:
        prog = int(job.progress)
        if job.status == JobStatusEnum.PROCESSING and prog < 1:
            prog = 1 if job.progress > 0 else prog
        if job.status == JobStatusEnum.PROCESSING and prog < 100:
            stale = False
            if job.started_at is not None:
                age_s = (now - job.started_at).total_seconds()
                if int(job.progress) < 1 and age_s > 180:
                    stale = True
                elif age_s > 600 and prog < 50:
                    stale = True
            if stale:
                prog_line = (
                    f"прогресс {prog}% — давно нет движения. "
                    "Детали → «Повторить рендер» или подождите авто-восстановление (~3 мин)"
                )
            else:
                prog_line = f"прогресс {prog}% (кодирование FFmpeg на сервере)"
        elif job.status == JobStatusEnum.QUEUED:
            prog_line = "в очереди — выполняется предыдущая задача" if prog == 0 else f"прогресс {prog}%"
        else:
            prog_line = f"прогресс {prog}%"
        lines.append(
            f"#{job.id} • {job.source_filename}\n"
            f"{job.status.value} • {job.variants_count} вар. • {_job_mode_label(job)}\n"
            f"{prog_line}"
        )
        buttons.append(
            [InlineKeyboardButton(text=f"Детали #{job.id}", callback_data=f"hist:{job.id}")]
        )
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="menu:main")])
    await callback.message.edit_text(
        "📂 История обработок:\n\n" + "\n\n".join(lines[:10]),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


@router.callback_query(F.data.regexp(r"^hist:\d+$"))
async def history_detail(callback: CallbackQuery) -> None:
    job_id = int(callback.data.split(":")[-1])

    def load(session):
        user = UserRepository(session).get_or_create(
            callback.from_user.id,
            callback.from_user.username,
        )
        return JobService(session).get_job(job_id, user.id)

    job = await run_db(load)
    if not job:
        await callback.answer("Задача не найдена", show_alert=True)
        return

    outputs = "\n".join(
        f"  v{o.variant_number}: {o.status.value} ({o.file_size} bytes)"
        for o in sorted(job.outputs, key=lambda x: x.variant_number)
    ) or "  (нет файлов)"

    text = (
        f"Задача #{job.id}\n"
        f"Файл: {job.source_filename}\n"
        f"Режим: {_job_mode_label(job)}\n"
        f"Статус: {job.status.value}\n"
        f"Прогресс: {int(job.progress)}%\n"
        f"Вариантов: {job.variants_count}\n"
        f"Ошибка: {job.error_message or '—'}\n\n"
        f"Результаты:\n{outputs}"
    )
    rows = []
    for o in sorted(job.outputs, key=lambda x: x.variant_number):
        if o.status == OutputFileStatus.READY and o.file_path:
            rows.append(
                [
                    InlineKeyboardButton(
                        text=f"📤 Отправить v{o.variant_number}",
                        callback_data=f"hist:resend:{job_id}:{o.variant_number}",
                    )
                ]
            )
    if job.status in {JobStatusEnum.QUEUED, JobStatusEnum.PROCESSING, JobStatusEnum.PENDING}:
        rows.append(
            [InlineKeyboardButton(text="⏹ Отменить", callback_data=f"hist:cancel:{job_id}")]
        )
    finished = {
        JobStatusEnum.COMPLETED,
        JobStatusEnum.FAILED,
        JobStatusEnum.PARTIALLY_COMPLETED,
        JobStatusEnum.CANCELLED,
    }
    if job.processing_profile and job.status in finished:
        rows.append(
            [
                InlineKeyboardButton(
                    text="🎚 Переуникализировать (другая сила)",
                    callback_data=f"hist:rerender:{job_id}",
                )
            ]
        )
    rows.append(
        [InlineKeyboardButton(text="🔁 Заново (та же сила)", callback_data=f"hist:retry:{job_id}")]
    )
    rows.append([InlineKeyboardButton(text="🗑 Удалить результаты", callback_data=f"hist:del:{job_id}")])
    rows.append([InlineKeyboardButton(text="◀️ История", callback_data="menu:history")])

    await callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await callback.answer()


@router.callback_query(F.data.startswith("hist:resend:"))
async def history_resend(callback: CallbackQuery) -> None:
    parts = callback.data.split(":")
    job_id = int(parts[2])
    variant = int(parts[3])

    def load(session):
        user = UserRepository(session).get_or_create(
            callback.from_user.id,
            callback.from_user.username,
        )
        job = JobService(session).get_job(job_id, user.id)
        if not job:
            return None
        for o in job.outputs:
            if o.variant_number == variant:
                return o
        return None

    output = await run_db(load)
    if not output or output.status != OutputFileStatus.READY:
        await callback.answer("Файл недоступен", show_alert=True)
        return
    ok = resend_variant(callback.from_user.id, output.file_path, variant)
    await callback.answer("Отправлено в чат" if ok else "Не удалось отправить")


@router.callback_query(F.data.startswith("hist:cancel:"))
async def history_cancel(callback: CallbackQuery) -> None:
    job_id = int(callback.data.split(":")[-1])

    def work(session):
        user = UserRepository(session).get_or_create(
            callback.from_user.id,
            callback.from_user.username,
        )
        return JobService(session).cancel_job(job_id, user.id)

    ok = await run_db(work)
    await callback.answer("Задача отменена" if ok else "Нельзя отменить", show_alert=True)


@router.callback_query(F.data.startswith("hist:retry:"))
async def history_retry(callback: CallbackQuery) -> None:
    job_id = int(callback.data.split(":")[-1])

    def work(session):
        user = UserRepository(session).get_or_create(
            callback.from_user.id,
            callback.from_user.username,
        )
        return JobService(session).requeue_job(job_id, user.id)

    new_job = await run_db(work)
    if not new_job:
        await callback.answer(
            "Не удалось повторить (нет исходника или режима обработки)",
            show_alert=True,
        )
        return
    await callback.answer(f"Задача #{new_job.id} в очереди")
    await callback.message.answer(
        f"🔁 Заново с тем же исходником.\nЗадача #{new_job.id} • {_job_mode_label(new_job)} • "
        f"{new_job.variants_count} файл(ов)."
    )


@router.callback_query(F.data.startswith("hist:rerender:"))
async def history_pick_rerender_strength(callback: CallbackQuery) -> None:
    job_id = int(callback.data.split(":")[-1])

    def load(session):
        user = UserRepository(session).get_or_create(
            callback.from_user.id,
            callback.from_user.username,
        )
        return JobService(session).get_job(job_id, user.id)

    job = await run_db(load)
    if not job or not job.processing_profile:
        await callback.answer("Только для стандартной уникализации", show_alert=True)
        return
    if job.status not in {
        JobStatusEnum.COMPLETED,
        JobStatusEnum.FAILED,
        JobStatusEnum.PARTIALLY_COMPLETED,
        JobStatusEnum.CANCELLED,
    }:
        await callback.answer("Дождитесь завершения текущей задачи", show_alert=True)
        return

    await callback.message.edit_text(
        f"Задача #{job_id} • {job.source_filename}\n\n"
        "Исходник на сервере сохранён. Выберите силу для новой обработки:",
        reply_markup=history_rerender_strength_kb(job_id),
    )
    await callback.answer()


@router.callback_query(F.data.regexp(r"^hist:redir:\d+:(soft|medium|strong)$"))
async def history_rerender_with_strength(callback: CallbackQuery) -> None:
    parts = callback.data.split(":")
    job_id = int(parts[2])
    profile_value = parts[3]

    try:
        profile = ProcessingProfile(profile_value)
    except ValueError:
        await callback.answer("Неизвестный профиль", show_alert=True)
        return

    def work(session):
        user = UserRepository(session).get_or_create(
            callback.from_user.id,
            callback.from_user.username,
        )
        return JobService(session).rerender_from_job(
            job_id,
            user.id,
            processing_profile=profile.value,
        )

    new_job = await run_db(work)
    if not new_job:
        await callback.answer(
            "Не удалось: нет исходника на сервере (загрузите MP4 снова)",
            show_alert=True,
        )
        return
    label = PROFILE_LABELS[profile]
    await callback.answer(f"Задача #{new_job.id} в очереди")
    await callback.message.answer(
        f"🎚 Переуникализация.\nЗадача #{new_job.id}\n{label}\n"
        f"Файл: {new_job.source_filename}"
    )


@router.callback_query(F.data.startswith("hist:del:"))
async def history_delete_outputs(callback: CallbackQuery) -> None:
    job_id = int(callback.data.split(":")[-1])

    def work(session):
        user = UserRepository(session).get_or_create(
            callback.from_user.id,
            callback.from_user.username,
        )
        return JobService(session).delete_job_outputs(job_id, user.id)

    ok = await run_db(work)
    await callback.answer("Результаты удалены" if ok else "Не удалось")