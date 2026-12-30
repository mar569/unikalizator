from __future__ import annotations

import logging
import sys
import time

from alembic import command
from alembic.config import Config

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_LOCK_KEY = "reels:alembic:migrate_lock"


def _redis_client():
    import redis

    settings = get_settings()
    return redis.from_url(settings.redis_url, decode_responses=True)


def run_migrations(*, wait_lock_seconds: int = 120) -> int:
    """Run Alembic upgrade head with a Redis lock (single runner)."""
    settings = get_settings()
    client = _redis_client()
    deadline = time.time() + wait_lock_seconds

    while time.time() < deadline:
        if client.set(_LOCK_KEY, "1", nx=True, ex=300):
            break
        logger.info("Waiting for migration lock...")
        time.sleep(2)
    else:
        logger.error("Could not acquire migration lock")
        return 1

    try:
        cfg = Config(str(settings.project_root / "alembic.ini"))
        cfg.set_main_option("script_location", str(settings.project_root / "migrations"))
        logger.info("Running alembic upgrade head")
        command.upgrade(cfg, "head")
        return 0
    except Exception:
        logger.exception("Migration failed")
        return 1
    finally:
        client.delete(_LOCK_KEY)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    raise SystemExit(run_migrations())