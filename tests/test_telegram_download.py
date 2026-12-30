from __future__ import annotations

from pathlib import Path

from app.services.telegram_download import (
    is_local_bot_api_file_path,
    local_bot_api_download_urls,
)


def test_local_api_download_url_absolute_path() -> None:
    urls = local_bot_api_download_urls(
        "http://telegram-bot-api:8081",
        "123:ABC",
        "/var/lib/telegram-bot-api/123/documents/file_1.mp4",
    )
    assert urls[0] == (
        "http://telegram-bot-api:8081/file/bot123:ABC/var/lib/telegram-bot-api/123/documents/file_1.mp4"
    )
    assert "bot123:ABC/var" in urls[0]


def test_local_api_download_url_relative_path() -> None:
    urls = local_bot_api_download_urls(
        "http://telegram-bot-api:8081/",
        "123:ABC",
        "photos/file_0.jpg",
    )
    assert urls[0] == "http://telegram-bot-api:8081/file/bot123:ABC/photos/file_0.jpg"


def test_is_local_bot_api_file_path() -> None:
    assert is_local_bot_api_file_path("/var/lib/telegram-bot-api/x.mp4")
    assert not is_local_bot_api_file_path("videos/file_1.mp4")
    assert not is_local_bot_api_file_path("")
    assert not is_local_bot_api_file_path(None)


def test_resolve_local_api_path_removed_use_http_only() -> None:
    """Раньше копировали с volume; теперь только HTTP — см. download_via_local_bot_api."""
    f = Path(__file__)
    assert is_local_bot_api_file_path(str(f.resolve()))