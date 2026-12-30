from __future__ import annotations

from pathlib import Path

import pytest

from app.services.telegram_download import (
    TelegramDownloadError,
    is_local_bot_api_file_path,
    resolve_local_bot_api_path,
)


def test_is_local_bot_api_file_path() -> None:
    assert is_local_bot_api_file_path("/var/lib/telegram-bot-api/x.mp4")
    assert not is_local_bot_api_file_path("videos/file_1.mp4")
    assert not is_local_bot_api_file_path("")


def test_resolve_local_bot_api_path_existing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.services.telegram_download.local_api_files_root",
        lambda: tmp_path,
    )
    inner = tmp_path / "123" / "documents"
    inner.mkdir(parents=True)
    f = inner / "file_0.mp4"
    f.write_bytes(b"1")
    assert resolve_local_bot_api_path(str(f)) == f
    assert resolve_local_bot_api_path("123/documents/file_0.mp4") == f


def test_resolve_local_api_permission_denied(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.services.telegram_download as mod

    class BadPath(Path):
        def is_file(self) -> bool:  # type: ignore[override]
            raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(mod, "Path", lambda p: BadPath(p) if "var" in str(p) else Path(p))
    with pytest.raises(TelegramDownloadError, match="Нет доступа"):
        resolve_local_bot_api_path("/var/lib/telegram-bot-api/x.mp4")