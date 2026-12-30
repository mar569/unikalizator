from __future__ import annotations

from pathlib import Path

from app.services.telegram_download import _resolve_local_api_path


def test_resolve_local_api_path_existing_file(tmp_path: Path, monkeypatch) -> None:
    f = tmp_path / "x.mp4"
    f.write_bytes(b"abc")
    assert _resolve_local_api_path(str(f)) == f


def test_resolve_relative_under_api_root(tmp_path: Path, monkeypatch) -> None:
    import app.services.telegram_download as mod

    monkeypatch.setattr(mod, "_LOCAL_API_FILES_ROOT", tmp_path)
    inner = tmp_path / "123" / "documents"
    inner.mkdir(parents=True)
    f = inner / "file_0.mp4"
    f.write_bytes(b"1")
    assert _resolve_local_api_path("123/documents/file_0.mp4") == f