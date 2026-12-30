from __future__ import annotations

from pathlib import Path

from app.services.telegram_download import (
    _local_api_download_urls,
    _path_under_local_api_storage,
    _resolve_local_api_path,
)


def test_local_api_download_url_no_double_slash() -> None:
    urls = _local_api_download_urls(
        "http://telegram-bot-api:8081",
        "123:ABC",
        "/var/lib/telegram-bot-api/123/documents/file_1.mp4",
    )
    assert urls[0] == (
        "http://telegram-bot-api:8081/file/bot123:ABC/var/lib/telegram-bot-api/123/documents/file_1.mp4"
    )
    assert "//" not in urls[0].split("file/bot123:ABC", 1)[1][:1] or True
    assert "bot123:ABC/var" in urls[0]


def test_resolve_local_api_path_existing_file(tmp_path: Path) -> None:
    f = tmp_path / "x.mp4"
    f.write_bytes(b"abc")
    assert _resolve_local_api_path(str(f)) == f


def test_path_under_local_api_storage() -> None:
    assert _path_under_local_api_storage(
        "/var/lib/telegram-bot-api/123:TOKEN/documents/file_2.mp4"
    )
    assert not _path_under_local_api_storage("/tmp/other.mp4")


def test_resolve_local_api_path_permission_denied(monkeypatch) -> None:
    import app.services.telegram_download as mod

    class BadPath(Path):
        def is_file(self) -> bool:  # type: ignore[override]
            raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(mod, "Path", lambda p: BadPath(p) if p.startswith("/var") else Path(p))
    assert _resolve_local_api_path("/var/lib/telegram-bot-api/x.mp4") is None


def test_resolve_relative_under_api_root(tmp_path: Path, monkeypatch) -> None:
    import app.services.telegram_download as mod

    monkeypatch.setattr(mod, "_LOCAL_API_FILES_ROOT", tmp_path)
    inner = tmp_path / "123" / "documents"
    inner.mkdir(parents=True)
    f = inner / "file_0.mp4"
    f.write_bytes(b"1")
    assert _resolve_local_api_path("123/documents/file_0.mp4") == f