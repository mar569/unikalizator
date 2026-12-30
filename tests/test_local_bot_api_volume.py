from __future__ import annotations

from app.core.config import get_settings
from app.services.local_bot_api_volume import inspect_local_bot_api_volume


def test_inspect_skipped_without_local_api(monkeypatch) -> None:
    get_settings.cache_clear()
    monkeypatch.delenv("TELEGRAM_API_BASE_URL", raising=False)
    status = inspect_local_bot_api_volume()
    assert not status.configured
    assert not status.ok


def test_inspect_missing_mount(monkeypatch) -> None:
    get_settings.cache_clear()
    monkeypatch.setenv("TELEGRAM_API_BASE_URL", "http://telegram-bot-api:8081")
    monkeypatch.setenv("TELEGRAM_LOCAL_FILES_ROOT", "/nonexistent/volume/root")

    status = inspect_local_bot_api_volume()
    assert status.configured
    assert not status.mounted
    assert not status.ok