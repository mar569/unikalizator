from __future__ import annotations

from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from app.core.config import get_settings
from app.core.security import is_telegram_admin, parse_admin_ids


class AdminAuthMiddleware(BaseMiddleware):
    def __init__(self) -> None:
        settings = get_settings()
        self._allowed = parse_admin_ids(settings.telegram_admin_ids)

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if user is None or not is_telegram_admin(user.id, self._allowed):
            if isinstance(event, Message):
                await event.answer("⛔ Доступ запрещён. Ваш Telegram ID не в списке администраторов.")
            elif isinstance(event, CallbackQuery):
                await event.answer("Доступ запрещён", show_alert=True)
            return None
        return await handler(event, data)