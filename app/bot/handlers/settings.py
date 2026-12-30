from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery

from app.bot.keyboards.common import back_to_menu_kb
from app.core.config import get_settings

router = Router(name="settings")


@router.callback_query(F.data == "menu:settings")
async def show_settings(callback: CallbackQuery) -> None:
    settings = get_settings()
    text = (
        "⚙️ Настройки приложения\n\n"
        f"Среда: {settings.app_env}\n"
        f"Хранилище: {settings.storage_path}\n"
        f"Лимит размера: {settings.max_video_size_mb} MB\n"
        f"Лимит длительности: {settings.max_video_duration_seconds} с\n"
        f"Макс. вариантов: {settings.max_variants}\n"
        f"Параллельных рендеров: {settings.max_concurrent_renders}\n"
        f"Экспорт по умолчанию: {settings.default_output_width}×{settings.default_output_height}"
    )
    await callback.message.edit_text(text, reply_markup=back_to_menu_kb())
    await callback.answer()