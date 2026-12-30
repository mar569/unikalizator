from __future__ import annotations

import logging
import shutil
from functools import lru_cache
from pathlib import Path

from app.core.config import get_settings

logger = logging.getLogger(__name__)


@lru_cache
def resolve_drawtext_font() -> Path | None:
    """Return a .ttf file path for FFmpeg drawtext (avoids fontconfig on Windows)."""
    settings = get_settings()
    candidates: list[Path] = []

    project_fonts = settings.project_root / "fonts"
    for name in ("DejaVuSans.ttf", "arial.ttf", "Arial.ttf"):
        candidates.append(project_fonts / name)

    windir = Path("C:/Windows/Fonts")
    if windir.is_dir():
        for name in ("arial.ttf", "Arial.ttf", "segoeui.ttf", "DejaVuSans.ttf"):
            candidates.append(windir / name)

    for path in candidates:
        if path.is_file():
            logger.debug("Using drawtext font: %s", path)
            return path

    logger.warning("No TTF font found for drawtext; text overlays may fail")
    return None


def ensure_project_font() -> Path | None:
    """Copy system Arial into fonts/ if project has no font yet (local dev on Windows)."""
    settings = get_settings()
    target = settings.project_root / "fonts" / "DejaVuSans.ttf"
    if target.is_file():
        return target

    source = resolve_drawtext_font()
    if source is None:
        return None

    target.parent.mkdir(parents=True, exist_ok=True)
    if source.resolve() != target.resolve():
        try:
            shutil.copy2(source, target)
            resolve_drawtext_font.cache_clear()
            return target
        except OSError:
            return source
    return source