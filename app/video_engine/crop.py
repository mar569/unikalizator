from __future__ import annotations

from app.schemas.template import AspectRatio, VideoSettings
from app.video_engine.probe import VideoStreamInfo


def target_dimensions(aspect: AspectRatio, export_width: int, export_height: int) -> tuple[int, int]:
    if aspect == AspectRatio.R9_16:
        return export_width, export_height
    if aspect == AspectRatio.R4_5:
        return export_width, int(export_width * 5 / 4)
    if aspect == AspectRatio.R1_1:
        side = min(export_width, export_height)
        return side, side
    if aspect == AspectRatio.R16_9:
        return export_width, int(export_width * 9 / 16)
    return export_width, export_height


def build_scale_crop_filter(
    video: VideoSettings,
    source: VideoStreamInfo,
    out_w: int,
    out_h: int,
) -> str:
    tw, th = target_dimensions(video.aspect_ratio, out_w, out_h)
    tw -= tw % 2
    th -= th % 2

    filters: list[str] = [
        f"scale={tw}:{th}:force_original_aspect_ratio=increase:flags=lanczos",
    ]

    # Center crop with editorial offset (after scale, iw/ih are scaled dimensions)
    shift_x = max(-0.5, min(0.5, video.crop_x * 0.25))
    shift_y = max(-0.5, min(0.5, video.crop_y * 0.25))
    x_expr = f"(iw-{tw})/2+({shift_x})*(iw-{tw})"
    y_expr = f"(ih-{th})/2+({shift_y})*(ih-{th})"
    filters.append(f"crop={tw}:{th}:{x_expr}:{y_expr}")

    if video.rotation != 0.0:
        filters.append(f"rotate={video.rotation}*PI/180:fillcolor=black")

    if video.scale != 1.0:
        zoom_w = max(2, int(tw / video.scale) - int(tw / video.scale) % 2)
        zoom_h = max(2, int(th / video.scale) - int(th / video.scale) % 2)
        filters.append(f"crop={zoom_w}:{zoom_h}:(iw-{zoom_w})/2:(ih-{zoom_h})/2")
        filters.append(f"scale={tw}:{th}:flags=lanczos")

    return ",".join(filters)