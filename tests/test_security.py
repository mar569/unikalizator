from __future__ import annotations

from app.core.security import is_telegram_admin, parse_admin_ids, resolve_safe_path


def test_parse_admin_ids() -> None:
    assert parse_admin_ids("123, 456 789") == frozenset({123, 456, 789})
    assert parse_admin_ids("") == frozenset()


def test_is_telegram_admin() -> None:
    allowed = frozenset({42})
    assert is_telegram_admin(42, allowed) is True
    assert is_telegram_admin(43, allowed) is False
    assert is_telegram_admin(42, frozenset()) is False


def test_resolve_safe_path(tmp_path) -> None:
    base = tmp_path / "files_root"
    base.mkdir(parents=True, exist_ok=True)
    safe = resolve_safe_path(str(base), "clip.mp4")
    assert safe is not None
    assert safe.endswith("clip.mp4")
    assert resolve_safe_path(str(base), "../etc/passwd") is None
    assert resolve_safe_path(str(base), "sub/dir.mp4") is None