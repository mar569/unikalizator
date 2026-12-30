from __future__ import annotations

import asyncio
import logging

from aiogram import Dispatcher
from aiogram.exceptions import TelegramNetworkError, TelegramServerError
from aiogram.fsm.storage.memory import MemoryStorage

from app.bot.factory import create_bot
from app.bot.handlers import setup_routers
from app.bot.middlewares import AdminAuthMiddleware
from app.bot.polling_lock import PollingLockError, RedisPollingLock
from app.core.config import get_settings
from app.core.logging import setup_logging

logger = logging.getLogger(__name__)

_BACKOFF_SECONDS = (3, 5, 10, 20, 30, 60)


async def run_polling() -> None:
    settings = get_settings()
    setup_logging(settings.log_level)
    settings.ensure_storage_dirs()

    if not settings.bot_polling_enabled:
        logger.error("BOT_POLLING_ENABLED=false — bot process exiting")
        raise SystemExit(1)

    lock = RedisPollingLock()
    lock.acquire()
    await lock.start_renewal()

    bot = create_bot()
    dp = Dispatcher(storage=MemoryStorage())
    dp.update.middleware(AdminAuthMiddleware())
    setup_routers(dp)

    logger.info("Telegram long polling starting (%s)", settings.redacted_summary())

    attempt = 0
    try:
        while True:
            try:
                await dp.start_polling(
                    bot,
                    handle_signals=True,
                    polling_timeout=30,
                    allowed_updates=dp.resolve_used_update_types(),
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