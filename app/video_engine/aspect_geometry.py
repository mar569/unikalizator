from __future__ import annotations

import json
from pathlib import Path

from app.core.config import get_settings
from app.core.ffmpeg import FFmpegError, run_command
from app.video_engine.probe import VideoStreamInfo, display_dimensions, probe_video


def aspect_ratio(width: int, height: int) -> float:
    if height <= 0:
        raise ValueError("invalid height")
    return width / height


def export_size_preserving_aspect(
    source: VideoStreamInfo,
    *,
    max_width: int,
    max_height: int,
    match_source_resolution: bool = True,
) -> tuple[int, int]:
    """
    Размер кода с сохранением DAR исходника.
    Только равномерный scale вниз (никогда вверх), чётные пиксели.
    """
    disp_w, disp_h = display_dimensions(
        source.width,
        source.height,
        source.rotation_degrees,
    )
    if disp_w <= 0 or disp_h <= 0:
        raise ValueError("invalid source display dimensions")

    target_w, target_h = float(disp_w), float(disp_h)
    if not match_source_resolution or target_w > max_width or target_h > max_height:
        scale = min(1.0, max_width / target_w, max_height / target_h)
        target_w *= scale
        target_h *= scale

    ratio = disp_w / disp_h
    w = max(2, int(target_w))
    w -= w % 2
    h = max(2, int(round(w / ratio)))
    h -= h % 2
    if abs(aspect_ratio(w, h) - ratio) > 0.001:
        h = max(2, int(round(target_h)))
        h -= h % 2
        w = max(2, int(round(h * ratio)))
        w -= w % 2
    return w, h


def probe_stream_tags(path: Path) -> dict:
    settings = get_settings()
    args = [
        settings.ffprobe_bin,
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_streams",
        "-select_streams",
        "v:0",
        str(path),
    ]
    result = run_command(args, timeout_seconds=60)
    if result.returncode != 0:
        raise FFmpegError("ffprobe stream failed", result=result)
    data = json.loads(result.stdout or "{}")
    streams = data.get("streams") or []
    return streams[0] if streams else {}


def parse_sample_aspect_ratio(stream: dict) -> str:
    sar = stream.get("sample_aspect_ratio")
    if not sar or sar in {"N/A", "0:1"}:
        return "1:1"
    return str(sar)


def parse_display_aspect_ratio(stream: dict) -> str | None:
    dar = stream.get("display_aspect_ratio")
    if not dar or dar == "N/A":
        return None
    return str(dar)


def validate_uniqualize_geometry(
    source: VideoStreamInfo,
    output: VideoStreamInfo,
    output_path: Path,
    *,
    expected_width: int,
    expected_height: int,
    aspect_tolerance: float = 0.004,
) -> None:
    """FFprobe-уровень: размер, AR, SAR, отсутствие rotation в выходе."""
    if output.width != expected_width or output.height != expected_height:
        raise FFmpegError(
            f"output size {output.width}x{output.height}, expected {expected_width}x{expected_height}"
        )

    src_ar = aspect_ratio(source.display_width, source.display_height)
    out_ar = aspect_ratio(output.width, output.height)
    if src_ar > 0 and abs(src_ar - out_ar) / src_ar > aspect_tolerance:
        raise FFmpegError(
            f"aspect ratio drift: src={src_ar:.6f} out={out_ar:.6f} "
            f"({source.display_width}x{source.display_height} -> {output.width}x{output.height})"
        )

    if output.rotation_degrees % 360 != 0:
        raise FFmpegError(
            f"output must not carry rotation metadata (got {output.rotation_degrees}°)"
        )

    stream = probe_stream_tags(output_path)
    sar = parse_sample_aspect_ratio(stream)
    if sar not in {"1:1", "1/1"}:
        raise FFmpegError(f"output sample_aspect_ratio must be 1:1, got {sar}")

    dar = parse_display_aspect_ratio(stream)
    if dar:
        expected_dar = _ratio_to_dar_label(src_ar)
        if expected_dar and dar.replace("x", ":") != expected_dar.replace("x", ":"):
            # ffprobe may simplify 9:16 vs 9/16 — compare floats
            if not _dar_close(dar, expected_dar, tolerance=aspect_tolerance):
                raise FFmpegError(f"display_aspect_ratio {dar}, expected ~{expected_dar}")


def _ratio_to_dar_label(ratio: float) -> str | None:
    if abs(ratio - 9 / 16) < 0.02:
        return "9:16"
    if abs(ratio - 16 / 9) < 0.02:
        return "16:9"
    if abs(ratio - 1.0) < 0.02:
        return "1:1"
    return None


def _dar_close(a: str, b: str, *, tolerance: float) -> bool:
    def parse(s: str) -> float:
        s = s.replace("x", ":").replace("/", ":")
        num, den = s.split(":", 1)
        return float(num) / float(den)

    try:
        return abs(parse(a) - parse(b)) / max(parse(b), 1e-6) <= tolerance
    except (ValueError, ZeroDivisionError):
        return False