from __future__ import annotations

import logging

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.enums import ParseMode

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def create_bot() -> Bot:
    """Bot factory — swap session/API server here when moving to webhook later."""
    settings = get_settings()
    session: AiohttpSession | None = None
    if settings.telegram_api_base_url:
        api = TelegramAPIServer.from_base(settings.telegram_api_base_url.rstrip("/"))
        session = AiohttpSession(api=api)
        logger.info("Telegram API: custom base URL configured")
    return Bot(
        token=settings.bot_token,
        session=session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )