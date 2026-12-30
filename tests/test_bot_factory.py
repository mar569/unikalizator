from __future__ import annotations

import pytest

from app.bot.factory import create_bot
from app.core.config import get_settings


def test_create_bot_session_timeout_seconds(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BOT_TOKEN", "123456789:AAHxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx")
    monkeypatch.setenv("TELEGRAM_API_BASE_URL", "http://telegram-bot-api:8081")
    get_settings.cache_clear()
    bot = create_bot()
    assert bot.session.timeout == 7200.0 or bot.session.timeout == 7200
    get_settings.cache_clear()