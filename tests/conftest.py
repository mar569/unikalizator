from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path

import pytest

from app.core.config import get_settings

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
_STORAGE = _PROJECT_ROOT / "storage"


@pytest.fixture(autouse=True)
def _test_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Generator[None, None, None]:
    storage = tmp_path / "storage"
    (storage / "input").mkdir(parents=True)
    (storage / "output").mkdir(parents=True)
    (storage / "temp").mkdir(parents=True)

    monkeypatch.setenv("BOT_TOKEN", "test-token")
    monkeypatch.setenv("TELEGRAM_ADMIN_IDS", "12345,67890")
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://reels:reels@localhost:5432/reels_test",
    )
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/1")
    monkeypatch.setenv("APP_ENV", "testing")
    monkeypatch.setenv("STORAGE_PATH", str(storage))

    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
    os.environ.pop("STORAGE_PATH", None)