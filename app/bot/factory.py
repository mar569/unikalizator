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
    """Bot factory — Local Bot API when TELEGRAM_API_BASE_URL is set."""
    settings = get_settings()
    # aiogram ожидает timeout в секундах (float), не aiohttp.ClientTimeout.
    timeout_sec = float(settings.telegram_http_timeout_seconds)
    session: AiohttpSession | None = None
    if settings.telegram_api_base_url:
        base = settings.telegram_api_base_url.rstrip("/")
        api = TelegramAPIServer.from_base(base)
        session = AiohttpSession(api=api, timeout=timeout_sec)
        logger.info("Telegram API: local server %s (timeout %ss)", base, settings.telegram_http_timeout_seconds)
    else:
        session = AiohttpSession(timeout=timeout_sec)
    return Bot(
        token=settings.bot_token,
        session=session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )