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
        f"Лимит длительности: {settings.max_video_duration_seconds} с "
        f"({settings.max_video_duration_seconds // 60} мин)\n"
        f"Макс. вариантов: {settings.max_variants}\n"
        f"Параллельных рендеров: {settings.max_concurrent_renders}\n"
        f"Уникализация: CRF {settings.uniqualize_crf}, preset {settings.uniqualize_ffmpeg_preset}, "
        f"режим {settings.uniqualize_quality_mode}\n"
        f"Экспорт до {settings.default_output_width}×{settings.default_output_height}, "
        f"FPS как в исходнике\n"
        f"Отправка в Telegram: до {settings.effective_telegram_max_send_mb} MB "
        f"(в .env TELEGRAM_MAX_SEND_MB={settings.telegram_max_send_mb}; "
        f"Local API: {'да' if settings.uses_local_telegram_api else 'нет'})"
    )
    await callback.message.edit_text(text, reply_markup=back_to_menu_kb())
    await callback.answer()