from __future__ import annotations

import asyncio
import logging

from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware, Dispatcher
from aiogram.exceptions import TelegramNetworkError, TelegramServerError
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import TelegramObject

from app.bot.factory import create_bot
from app.bot.handlers import setup_routers
from app.bot.middlewares import AdminAuthMiddleware
from app.bot.polling_lock import PollingLockError, RedisPollingLock
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.core.security import parse_admin_ids
from app.services.local_bot_api_volume import log_local_bot_api_volume_status

logger = logging.getLogger(__name__)

_BACKOFF_SECONDS = (3, 5, 10, 20, 30, 60)

_ALLOWED_UPDATES = [
    "message",
    "edited_message",
    "callback_query",
]


class _UpdateLogMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        uid = getattr(user, "id", None)
        logger.info("telegram update: %s user=%s", type(event).__name__, uid)
        return await handler(event, data)


async def _prepare_telegram_session(bot) -> None:
    settings = get_settings()
    me = await bot.get_me()
    logger.info("Bot authorized as @%s (id=%s)", me.username, me.id)
    if settings.telegram_api_base_url:
        logger.info("Using local Telegram API at %s", settings.telegram_api_base_url)
    log_local_bot_api_volume_status()
    webhook = await bot.get_webhook_info()
    if webhook.url:
        logger.warning("Webhook was set (%s), removing for polling", webhook.url)
    await bot.delete_webhook(drop_pending_updates=True)
    logger.info("Long polling ready (dropped pending updates)")


async def run_polling() -> None:
    settings = get_settings()
    setup_logging(settings.log_level)
    settings.ensure_storage_dirs()

    if not settings.bot_polling_enabled:
        logger.error("BOT_POLLING_ENABLED=false — bot process exiting")
        raise SystemExit(1)
    if not settings.bot_token.strip():
        logger.error("BOT_TOKEN не задан")
        raise SystemExit(1)
    admins = parse_admin_ids(settings.telegram_admin_ids)
    if not admins:
        logger.error("TELEGRAM_ADMIN_IDS пуст — укажите свой Telegram ID")
        raise SystemExit(1)

    lock = RedisPollingLock()
    lock.acquire()
    await lock.start_renewal()

    bot = create_bot()
    dp = Dispatcher(storage=MemoryStorage())
    dp.update.middleware(_UpdateLogMiddleware())
    dp.update.middleware(AdminAuthMiddleware())
    setup_routers(dp)

    @dp.errors()
    async def on_error(event) -> bool:  # type: ignore[no-untyped-def]
        logger.exception("Unhandled error in update handler: %s", event.exception)
        return True

    await _prepare_telegram_session(bot)
    logger.info("Telegram long polling starting (%s)", settings.redacted_summary())

    attempt = 0
    try:
        while True:
            try:
                await dp.start_polling(
                    bot,
                    handle_signals=True,
                    polling_timeout=30,
                    allowed_updates=_ALLOWED_UPDATES,
                    drop_pending_updates=True,
                )
                break
            except (TelegramNetworkError, TelegramServerError, asyncio.TimeoutError) as exc:
                delay = _BACKOFF_SECONDS[min(attempt, len(_BACKOFF_SECONDS) - 1)]
                attempt += 1
                logger.warning(
                    "Telegram API unavailable (%s), retry in %ss (attempt %s)",
                    exc,
                    delay,
                    attempt,
                )
                await asyncio.sleep(delay)
    finally:
        await lock.release()
        await bot.session.close()
        logger.info("Telegram polling stopped cleanly")


def run_polling_entrypoint() -> None:
    try:
        asyncio.run(run_polling())
    except PollingLockError as exc:
        logger.error("%s", exc)
        raise SystemExit(2) from exc