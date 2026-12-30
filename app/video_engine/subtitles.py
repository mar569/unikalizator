from __future__ import annotations

from pathlib import Path

from app.core.fonts import ensure_project_font, resolve_drawtext_font
from app.schemas.template import TextOverlay, TextPosition, TextSettings


def build_subtitles_filter(text: TextSettings) -> str | None:
    if not text.captions_enabled or not text.captions_srt_path:
        return None
    path = Path(text.captions_srt_path)
    if not path.is_file():
        return None
    # Escape path for libavfilter (Windows-safe forward slashes)
    escaped = str(path.resolve()).replace("\\", "/")
    escaped = escaped.replace(":", "\\:")
    return f"subtitles='{escaped}'"


def build_drawtext_filters(text: TextSettings, *, font_dir: Path | None = None) -> list[str]:
    filters: list[str] = []
    if text.title.enabled and text.title.text.strip():
        filters.append(_drawtext(text.title, font_dir=font_dir))
    if text.subtitle.enabled and text.subtitle.text.strip():
        filters.append(_drawtext(text.subtitle, font_dir=font_dir))
    return filters


def _escape_drawtext(value: str) -> str:
    escaped = value.replace("\\", "\\\\")
    escaped = escaped.replace(":", "\\:")
    escaped = escaped.replace("'", "'\\''")
    return escaped


def _drawtext(overlay: TextOverlay, *, font_dir: Path | None) -> str:
    text = _escape_drawtext(overlay.text.strip())
    if overlay.position == TextPosition.TOP:
        y_expr = str(overlay.margin_y)
    elif overlay.position == TextPosition.CENTER:
        y_expr = "(h-text_h)/2"
    else:
        y_expr = f"h-text_h-{overlay.margin_y}"

    if overlay.align == "left":
        x_expr = "40"
    elif overlay.align == "right":
        x_expr = "w-text_w-40"
    else:
        x_expr = "(w-text_w)/2"

    font_path = ensure_project_font() or resolve_drawtext_font()
    font_part = ""
    if font_path is not None:
        # FFmpeg on Windows needs forward slashes in fontfile
        font_str = str(font_path).replace("\\", "/")
        font_part = f"fontfile='{_escape_drawtext(font_str)}':"

    clause = (
        f"drawtext={font_part}text='{text}':fontsize={overlay.font_size}:"
        f"fontcolor={overlay.color}:borderw={overlay.outline_width}:"
        f"bordercolor={overlay.outline_color}:x={x_expr}:y={y_expr}"
    )
    if overlay.duration_seconds is not None:
        end = overlay.start_seconds + overlay.duration_seconds
        clause += f":enable='between(t,{overlay.start_seconds},{end})'"
    elif overlay.start_seconds > 0:
        clause += f":enable='gte(t,{overlay.start_seconds})'"
    return clause