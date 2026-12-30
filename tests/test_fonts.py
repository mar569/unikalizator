from __future__ import annotations

from app.core.fonts import resolve_drawtext_font


def test_resolve_drawtext_font() -> None:
    path = resolve_drawtext_font()
    assert path is None or path.suffix.lower() == ".ttf"