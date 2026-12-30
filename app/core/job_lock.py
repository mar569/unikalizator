from __future__ import annotations

from contextlib import contextmanager

import redis

from app.core.config import get_settings

_JOB_LOCK_SECONDS = 3 * 60 * 60


@contextmanager
def job_process_lock(job_id: int):
    """Один Celery-task на job_id: защита от двойного recovery + «Повторить»."""
    settings = get_settings()
    client = redis.from_url(settings.redis_url)
    lock = client.lock(
        f"reels:job-process:{job_id}",
        timeout=_JOB_LOCK_SECONDS,
        blocking_timeout=0,
    )
    acquired = lock.acquire(blocking=False)
    try:
        yield acquired
    finally:
        if acquired:
            lock.release()