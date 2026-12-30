from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.bot.db import run_db
from app.bot.keyboards.common import back_to_menu_kb, main_menu_kb
from app.bot.keyboards.editor import (
    editor_audio_kb,
    editor_color_kb,
    editor_export_kb,
    editor_graphics_kb,
    editor_sections_kb,
    editor_text_kb,
    editor_video_kb,
)
from app.bot.keyboards.templates import delete_confirm_kb, template_actions_kb, templates_list_kb
from app.bot.states import TemplateCreateStates, TemplateEditorStates
from app.database.repositories import UserRepository
from app.schemas.template import AspectRatio, ColorPreset, TemplateConfig
from app.services.template_service import TemplateService

router = Router(name="templates")


def _user_id(session, telegram_id: int, username: str | None) -> int:
    return UserRepository(session).get_or_create(telegram_id, username).id


@router.callback_query(F.data == "menu:templates")
async def list_templates(callback: CallbackQuery) -> None:
    def load(session):
        uid = _user_id(session, callback.from_user.id, callback.from_user.username)
        return TemplateService(session).list_templates(uid)

    templates = await run_db(load)
    if not templates:
        from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="➕ Создать шаблон", callback_data="menu:create_template")],
                [InlineKeyboardButton(text="◀️ Назад", callback_data="menu:main")],
            ]
        )
        await callback.message.edit_text(
            "Шаблонов пока нет. Advanced-режим — только со своим шаблоном.",
            reply_markup=kb,
        )
    else:
        await callback.message.edit_text(
            "Мои шаблоны:",
            reply_markup=templates_list_kb(templates),
        )
    await callback.answer()


@router.callback_query(F.data == "menu:create_template")
async def create_template_start(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(TemplateCreateStates.waiting_name)
    await callback.message.edit_text("Введите название нового шаблона:")
    await callback.answer()


@router.message(TemplateCreateStates.waiting_name)
async def create_template_name(message: Message, state: FSMContext) -> None:
    name = (message.text or "").strip()
    if not name:
        await message.answer("Название не может быть пустым.")
        return
    await state.update_data(new_template_name=name)
    await state.set_state(TemplateCreateStates.waiting_description)
    await message.answer("Краткое описание (или /skip):")


@router.message(TemplateCreateStates.waiting_description)
async def create_template_finish(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    name = data["new_template_name"]
    description: str | None
    if message.text and message.text.strip() == "/skip":
        description = None
    else:
        description = (message.text or "").strip() or None

    def create(session):
        uid = _user_id(session, message.from_user.id, message.from_user.username)
        entity, _ = TemplateService(session).create(uid, name, description)
        return entity.id

    template_id = await run_db(create)
    await state.clear()
    await message.answer(
        f"Шаблон «{name}» создан.",
        reply_markup=editor_sections_kb(template_id),
    )


@router.callback_query(F.data.startswith("tpl:open:"))
async def open_template(callback: CallbackQuery) -> None:
    template_id = int(callback.data.split(":")[-1])

    def load(session):
        uid = _user_id(session, callback.from_user.id, callback.from_user.username)
        tpl = TemplateService(session).get_template(uid, template_id)
        if not tpl:
            return None
        cfg = TemplateService(session).load_config(tpl)
        return tpl, cfg

    result = await run_db(load)
    if not result:
        await callback.answer("Не найден", show_alert=True)
        return
    tpl, cfg = result
    text = (
        f"🧩 {tpl.name}\n"
        f"Версия: {tpl.version}\n"
        f"{tpl.description or ''}\n\n"
        f"Экспорт: {cfg.export.width}×{cfg.export.height} @ {cfg.export.fps}fps"
    )
    await callback.message.edit_text(text, reply_markup=template_actions_kb(template_id))
    await callback.answer()


@router.callback_query(F.data.startswith("tpl:edit:"))
async def edit_template(callback: CallbackQuery, state: FSMContext) -> None:
    template_id = int(callback.data.split(":")[-1])
    await state.set_state(TemplateEditorStates.editing)
    await state.update_data(editing_template_id=template_id)
    await callback.message.edit_text(
        "Advanced Editor — выберите группу настроек:",
        reply_markup=editor_sections_kb(template_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("ed:sec:"))
async def editor_section(callback: CallbackQuery) -> None:
    _, _, tid, section = callback.data.split(":", 3)
    template_id = int(tid)
    keyboards = {
        "video": editor_video_kb,
        "color": editor_color_kb,
        "audio": editor_audio_kb,
        "text": editor_text_kb,
        "graphics": editor_graphics_kb,
        "export": editor_export_kb,
    }
    kb = keyboards.get(section, editor_sections_kb)(template_id)
    await callback.message.edit_text(f"Раздел: {section}", reply_markup=kb)
    await callback.answer()


def _load_edit(session, uid: int, template_id: int) -> tuple | None:
    service = TemplateService(session)
    tpl = service.get_template(uid, template_id)
    if not tpl:
        return None
    cfg = service.load_config(tpl)
    return tpl, cfg, service


async def _mutate_config(callback: CallbackQuery, mutator) -> None:
    parts = callback.data.split(":")
    template_id = int(parts[-1])

    def work(session):
        uid = _user_id(session, callback.from_user.id, callback.from_user.username)
        loaded = _load_edit(session, uid, template_id)
        if not loaded:
            return None
        tpl, cfg, service = loaded
        mutator(cfg)
        service.update_config(tpl, cfg)
        return cfg

    cfg = await run_db(work)
    if cfg is None:
        await callback.answer("Шаблон не найден", show_alert=True)
        return
    await callback.answer("Сохранено")


@router.callback_query(F.data.startswith("ed:v:ar:"))
async def ed_video_ar(callback: CallbackQuery) -> None:
    aspect = callback.data.split(":")[-1]

    def mut(cfg: TemplateConfig) -> None:
        cfg.video.aspect_ratio = AspectRatio(aspect)

    await _mutate_config(callback, mut)


@router.callback_query(F.data.startswith("ed:v:cxm:"))
async def ed_video_cxm(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.video, "crop_x", max(-1.0, c.video.crop_x - 0.05)))


@router.callback_query(F.data.startswith("ed:v:cxp:"))
async def ed_video_cxp(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.video, "crop_x", min(1.0, c.video.crop_x + 0.05)))


@router.callback_query(F.data.startswith("ed:v:scm:"))
async def ed_video_scm(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.video, "scale", max(0.5, c.video.scale - 0.05)))


@router.callback_query(F.data.startswith("ed:v:scp:"))
async def ed_video_scp(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.video, "scale", min(3.0, c.video.scale + 0.05)))


@router.callback_query(F.data.startswith("ed:v:intro:"))
async def ed_video_intro(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.video, "intro_enabled", not c.video.intro_enabled))


@router.callback_query(F.data.startswith("ed:v:outro:"))
async def ed_video_outro(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.video, "outro_enabled", not c.video.outro_enabled))


@router.callback_query(F.data.startswith("ed:v:cym:"))
async def ed_video_cym(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.video, "crop_y", max(-1.0, c.video.crop_y - 0.05)))


@router.callback_query(F.data.startswith("ed:v:cyp:"))
async def ed_video_cyp(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.video, "crop_y", min(1.0, c.video.crop_y + 0.05)))


@router.callback_query(F.data.startswith("ed:v:spm:"))
async def ed_video_spm(callback: CallbackQuery) -> None:
    await _mutate_config(
        callback, lambda c: setattr(c.video, "playback_speed", max(0.5, c.video.playback_speed - 0.05))
    )


@router.callback_query(F.data.startswith("ed:v:spp:"))
async def ed_video_spp(callback: CallbackQuery) -> None:
    await _mutate_config(
        callback, lambda c: setattr(c.video, "playback_speed", min(2.0, c.video.playback_speed + 0.05))
    )


@router.callback_query(F.data.startswith("ed:t:cap:"))
async def ed_t_cap(callback: CallbackQuery) -> None:
    await _mutate_config(
        callback, lambda c: setattr(c.text, "captions_enabled", not c.text.captions_enabled)
    )


@router.callback_query(F.data.startswith("ed:t:srt:"))
async def ed_t_srt(callback: CallbackQuery, state: FSMContext) -> None:
    template_id = int(callback.data.split(":")[-1])
    await state.set_state(TemplateEditorStates.waiting_srt_file)
    await state.update_data(editing_template_id=template_id)
    await callback.message.answer("Отправьте файл субтитров .srt или .ass как документ.")
    await callback.answer()


@router.message(TemplateEditorStates.waiting_srt_file, F.document)
async def ed_t_srt_file(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    template_id = data["editing_template_id"]
    name = message.document.file_name or "subs.srt"
    if not name.lower().endswith((".srt", ".ass")):
        await message.answer("Нужен файл .srt или .ass")
        return

    from pathlib import Path

    from app.core.config import get_settings

    dest_dir = get_settings().storage_path / "subs" / str(message.from_user.id)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / name
    await message.bot.download(message.document.file_id, destination=dest)

    def work(session):
        uid = _user_id(session, message.from_user.id, message.from_user.username)
        loaded = _load_edit(session, uid, template_id)
        if not loaded:
            return False
        tpl, cfg, service = loaded
        cfg.text.captions_srt_path = str(dest)
        cfg.text.captions_enabled = True
        service.update_config(tpl, cfg)
        return True

    ok = await run_db(work)
    await state.set_state(TemplateEditorStates.editing)
    await message.answer(
        "Субтитры привязаны к шаблону." if ok else "Ошибка",
        reply_markup=editor_sections_kb(template_id),
    )


@router.callback_query(F.data.startswith("ed:g:logopath:"))
async def ed_g_logopath(callback: CallbackQuery, state: FSMContext) -> None:
    template_id = int(callback.data.split(":")[-1])
    await state.set_state(TemplateEditorStates.waiting_logo_path)
    await state.update_data(editing_template_id=template_id)
    await callback.message.answer(
        "Отправьте PNG-логотип документом или путь к файлу в assets/ (текстом)."
    )
    await callback.answer()


@router.message(TemplateEditorStates.waiting_logo_path)
async def ed_g_logo_path_value(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    template_id = data["editing_template_id"]
    path_str: str | None = None

    if message.document:
        from app.core.config import get_settings

        dest_dir = get_settings().project_root / "assets" / "logos" / str(message.from_user.id)
        dest_dir.mkdir(parents=True, exist_ok=True)
        name = message.document.file_name or "logo.png"
        dest = dest_dir / name
        await message.bot.download(message.document.file_id, destination=dest)
        path_str = str(dest)
    elif message.text:
        from pathlib import Path

        candidate = Path(message.text.strip())
        if candidate.is_file():
            path_str = str(candidate.resolve())

    if not path_str:
        await message.answer("Файл не найден. Отправьте PNG документом.")
        return

    def work(session):
        uid = _user_id(session, message.from_user.id, message.from_user.username)
        loaded = _load_edit(session, uid, template_id)
        if not loaded:
            return False
        tpl, cfg, service = loaded
        cfg.graphics.logo.asset_path = path_str
        cfg.graphics.logo.enabled = True
        service.update_config(tpl, cfg)
        return True

    ok = await run_db(work)
    await state.set_state(TemplateEditorStates.editing)
    await message.answer(
        "Логотип сохранён в шаблоне." if ok else "Ошибка",
        reply_markup=editor_sections_kb(template_id),
    )


@router.callback_query(F.data.startswith("ed:g:wm:"))
async def ed_g_wm(callback: CallbackQuery) -> None:
    await _mutate_config(
        callback, lambda c: setattr(c.graphics.watermark, "enabled", not c.graphics.watermark.enabled)
    )


@router.callback_query(F.data.startswith("ed:a:fin:"))
async def ed_a_fin(callback: CallbackQuery) -> None:
    await _mutate_config(
        callback, lambda c: setattr(c.audio, "fade_in_seconds", min(10.0, c.audio.fade_in_seconds + 0.5))
    )


@router.callback_query(F.data.startswith("ed:a:fout:"))
async def ed_a_fout(callback: CallbackQuery) -> None:
    await _mutate_config(
        callback, lambda c: setattr(c.audio, "fade_out_seconds", min(10.0, c.audio.fade_out_seconds + 0.5))
    )


@router.callback_query(F.data.startswith("ed:c:brm:"))
async def ed_c_brm(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.color, "brightness", max(-1.0, c.color.brightness - 0.05)))


@router.callback_query(F.data.startswith("ed:c:brp:"))
async def ed_c_brp(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.color, "brightness", min(1.0, c.color.brightness + 0.05)))


@router.callback_query(F.data.startswith("ed:c:ctm:"))
async def ed_c_ctm(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.color, "contrast", max(0.5, c.color.contrast - 0.05)))


@router.callback_query(F.data.startswith("ed:c:ctp:"))
async def ed_c_ctp(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.color, "contrast", min(2.0, c.color.contrast + 0.05)))


@router.callback_query(F.data.startswith("ed:c:stm:"))
async def ed_c_stm(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.color, "saturation", max(0.0, c.color.saturation - 0.05)))


@router.callback_query(F.data.startswith("ed:c:stp:"))
async def ed_c_stp(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.color, "saturation", min(3.0, c.color.saturation + 0.05)))


@router.callback_query(F.data.startswith("ed:c:gam:"))
async def ed_c_gam(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.color, "gamma", max(0.5, c.color.gamma - 0.05)))


@router.callback_query(F.data.startswith("ed:c:gap:"))
async def ed_c_gap(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.color, "gamma", min(2.0, c.color.gamma + 0.05)))


@router.callback_query(F.data.startswith("ed:c:hum:"))
async def ed_c_hum(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.color, "hue", max(-180.0, c.color.hue - 5.0)))


@router.callback_query(F.data.startswith("ed:c:hup:"))
async def ed_c_hup(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.color, "hue", min(180.0, c.color.hue + 5.0)))


@router.callback_query(F.data.startswith("ed:c:blm:"))
async def ed_c_blm(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.color, "blur", max(0.0, c.color.blur - 0.2)))


@router.callback_query(F.data.startswith("ed:c:blp:"))
async def ed_c_blp(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.color, "blur", min(10.0, c.color.blur + 0.2)))


@router.callback_query(F.data.startswith("ed:c:pr:"))
async def ed_c_preset(callback: CallbackQuery) -> None:
    preset = callback.data.split(":")[-1]

    def mut(cfg: TemplateConfig) -> None:
        cfg.color.preset = ColorPreset(preset)

    await _mutate_config(callback, mut)


@router.callback_query(F.data.startswith("ed:a:vlm:"))
async def ed_a_vlm(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.audio, "original_volume", max(0.0, c.audio.original_volume - 0.1)))


@router.callback_query(F.data.startswith("ed:a:vlp:"))
async def ed_a_vlp(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.audio, "original_volume", min(2.0, c.audio.original_volume + 0.1)))


@router.callback_query(F.data.startswith("ed:a:mute:"))
async def ed_a_mute(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.audio, "mute_original", not c.audio.mute_original))


@router.callback_query(F.data.startswith("ed:g:frame:"))
async def ed_g_frame(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.graphics, "frame_enabled", not c.graphics.frame_enabled))


@router.callback_query(F.data.startswith("ed:g:logo:"))
async def ed_g_logo(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.graphics.logo, "enabled", not c.graphics.logo.enabled))


@router.callback_query(F.data.startswith("ed:e:crfm:"))
async def ed_e_crfm(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.export, "crf", max(15, c.export.crf - 1)))


@router.callback_query(F.data.startswith("ed:e:crfp:"))
async def ed_e_crfp(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.export, "crf", min(35, c.export.crf + 1)))


@router.callback_query(F.data.startswith("ed:e:fps:"))
async def ed_e_fps(callback: CallbackQuery) -> None:
    fps = int(callback.data.split(":")[-1])
    await _mutate_config(callback, lambda c: setattr(c.export, "fps", fps))


@router.callback_query(F.data.startswith("ed:e:crfmode:"))
async def ed_e_crfmode(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.export, "video_bitrate_kbps", None))


@router.callback_query(F.data.startswith("ed:e:br:"))
async def ed_e_bitrate(callback: CallbackQuery) -> None:
    kbps = int(callback.data.split(":")[-1])

    def mut(cfg: TemplateConfig) -> None:
        cfg.export.video_bitrate_kbps = kbps

    await _mutate_config(callback, mut)


@router.callback_query(F.data.startswith("ed:t:toggle:"))
async def ed_t_toggle(callback: CallbackQuery) -> None:
    await _mutate_config(callback, lambda c: setattr(c.text.title, "enabled", not c.text.title.enabled))


@router.callback_query(F.data.startswith("ed:t:title:"))
async def ed_t_title(callback: CallbackQuery, state: FSMContext) -> None:
    template_id = int(callback.data.split(":")[-1])
    await state.set_state(TemplateEditorStates.waiting_text_value)
    await state.update_data(editing_template_id=template_id)
    await callback.message.answer("Введите новый текст заголовка:")
    await callback.answer()


@router.message(TemplateEditorStates.waiting_text_value)
async def ed_t_title_value(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    template_id = data["editing_template_id"]
    text = (message.text or "").strip()

    def work(session):
        uid = _user_id(session, message.from_user.id, message.from_user.username)
        loaded = _load_edit(session, uid, template_id)
        if not loaded:
            return False
        tpl, cfg, service = loaded
        cfg.text.title.text = text
        cfg.text.title.enabled = True
        service.update_config(tpl, cfg)
        return True

    ok = await run_db(work)
    await state.set_state(TemplateEditorStates.editing)
    await message.answer(
        "Заголовок обновлён." if ok else "Ошибка",
        reply_markup=editor_sections_kb(template_id),
    )


@router.callback_query(F.data.startswith("ed:save:"))
async def ed_save(callback: CallbackQuery) -> None:
    await callback.answer("Шаблон уже сохраняется при каждом изменении.", show_alert=True)


@router.callback_query(F.data.startswith("tpl:dup:"))
async def tpl_duplicate(callback: CallbackQuery) -> None:
    template_id = int(callback.data.split(":")[-1])

    def work(session):
        uid = _user_id(session, callback.from_user.id, callback.from_user.username)
        service = TemplateService(session)
        tpl = service.get_template(uid, template_id)
        if not tpl:
            return None
        new = service.duplicate(tpl, f"{tpl.name} (копия)")
        return new.id

    new_id = await run_db(work)
    await callback.answer("Дубликат создан" if new_id else "Ошибка", show_alert=True)


@router.callback_query(F.data.startswith("tpl:default:"))
async def tpl_default(callback: CallbackQuery) -> None:
    template_id = int(callback.data.split(":")[-1])

    def work(session):
        uid = _user_id(session, callback.from_user.id, callback.from_user.username)
        service = TemplateService(session)
        tpl = service.get_template(uid, template_id)
        if tpl:
            service.set_default(tpl)

    await run_db(work)
    await callback.answer("Шаблон по умолчанию установлен")


@router.callback_query(F.data.regexp(r"^tpl:del:\d+$"))
async def tpl_delete_ask(callback: CallbackQuery) -> None:
    template_id = int(callback.data.split(":")[-1])
    await callback.message.edit_text(
        "Удалить шаблон? Действие можно отменить только повторным созданием.",
        reply_markup=delete_confirm_kb(template_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("tpl:del_yes:"))
async def tpl_delete_confirm(callback: CallbackQuery) -> None:
    template_id = int(callback.data.split(":")[-1])

    def work(session):
        uid = _user_id(session, callback.from_user.id, callback.from_user.username)
        service = TemplateService(session)
        tpl = service.get_template(uid, template_id)
        if tpl:
            service.delete(tpl)

    await run_db(work)
    await callback.message.edit_text("Шаблон удалён.", reply_markup=main_menu_kb())
    await callback.answer()