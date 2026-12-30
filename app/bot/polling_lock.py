from __future__ import annotations

import asyncio
import logging
import os
import socket

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class PollingLockError(RuntimeError):
    pass


class RedisPollingLock:
    """Ensures only one bot process runs Telegram long polling."""

    def __init__(self) -> None:
        settings = get_settings()
        self._key = settings.bot_polling_lock_key
        self._ttl = settings.bot_polling_lock_ttl_seconds
        self._token = f"{socket.gethostname()}:{os.getpid()}"
        self._client = None
        self._renew_task: asyncio.Task | None = None

    def _redis(self):
        if self._client is None:
            import redis

            settings = get_settings()
            self._client = redis.from_url(settings.redis_url, decode_responses=True)
        return self._client

    def acquire(self) -> None:
        client = self._redis()
        if not client.set(self._key, self._token, nx=True, ex=self._ttl):
            holder = client.get(self._key)
            raise PollingLockError(
                f"Another bot instance holds polling lock ({holder}). "
                "Stop duplicate bot containers or local polling."
            )
        logger.info("Acquired polling lock as %s", self._token)

    async def _renew_loop(self) -> None:
        client = self._redis()
        while True:
            await asyncio.sleep(max(5, self._ttl // 3))
            current = client.get(self._key)
            if current != self._token:
                logger.error("Polling lock lost (holder=%s)", current)
                raise PollingLockError("Polling lock lost")
            client.expire(self._key, self._ttl)

    async def start_renewal(self) -> None:
        self._renew_task = asyncio.create_task(self._renew_loop())

    async def release(self) -> None:
        if self._renew_task:
            self._renew_task.cancel()
            try:
                await self._renew_task
            except asyncio.CancelledError:
                pass
        client = self._redis()
        if client.get(self._key) == self._token:
            client.delete(self._key)
            logger.info("Released polling lock")