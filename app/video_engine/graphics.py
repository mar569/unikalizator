from __future__ import annotations

from pathlib import Path

from dataclasses import dataclass

from app.schemas.template import GraphicsSettings


@dataclass(slots=True)
class OverlayInput:
    path: Path
    x: int
    y: int
    opacity: float
    label: str


def frame_drawbox_filter(graphics: GraphicsSettings, width: int, height: int) -> str | None:
    if not graphics.frame_enabled or graphics.frame_width <= 0:
        return None
    color = graphics.frame_color.lstrip("#")
    t = graphics.frame_width
    return f"drawbox=x=0:y=0:w=iw:h=ih:color=0x{color}@{1}:t={t}"


def collect_overlays(
    graphics: GraphicsSettings,
    *,
    width: int,
    height: int,
) -> list[OverlayInput]:
    overlays: list[OverlayInput] = []
    if graphics.logo.enabled:
        path = _resolve_asset(graphics.logo.asset_path)
        if path:
            overlays.append(
                OverlayInput(
                    path=path,
                    x=int(width * graphics.logo.x),
                    y=int(height * graphics.logo.y),
                    opacity=graphics.logo.opacity,
                    label="logo",
                )
            )
    if graphics.watermark.enabled:
        path = _resolve_asset(graphics.watermark.asset_path)
        if path:
            overlays.append(
                OverlayInput(
                    path=path,
                    x=int(width * graphics.watermark.x),
                    y=int(height * graphics.watermark.y),
                    opacity=graphics.watermark.opacity,
                    label="watermark",
                )
            )
    return overlays


def build_graphics_filters(
    graphics: GraphicsSettings,
    *,
    width: int,
    height: int,
) -> list[str]:
    """Legacy vf-only filters (frame via drawbox). Overlays use filter_complex."""
    filt = frame_drawbox_filter(graphics, width, height)
    return [filt] if filt else []


def _resolve_asset(path: str | None) -> Path | None:
    if not path:
        return None
    candidate = Path(path)
    if candidate.is_file():
        return candidate
    return None