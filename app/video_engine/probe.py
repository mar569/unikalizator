from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from app.core.config import get_settings
from app.core.ffmpeg import FFmpegError, run_command


@dataclass(frozen=True, slots=True)
class VideoStreamInfo:
    width: int
    height: int
    fps: float
    duration: float
    codec: str | None
    has_audio: bool
    rotation_degrees: int = 0

    @property
    def display_width(self) -> int:
        w, _h = display_dimensions(self.width, self.height, self.rotation_degrees)
        return w

    @property
    def display_height(self) -> int:
        _w, h = display_dimensions(self.width, self.height, self.rotation_degrees)
        return h


def display_dimensions(width: int, height: int, rotation_degrees: int) -> tuple[int, int]:
    """Размер кадра после учёта rotate/displaymatrix (как видит зритель)."""
    r = int(rotation_degrees) % 360
    if r in {90, 270}:
        return height, width
    return width, height


def _parse_rotation_degrees(video_stream: dict) -> int:
    tags = video_stream.get("tags") or {}
    if "rotate" in tags:
        try:
            return int(float(tags["rotate"]))
        except (TypeError, ValueError):
            pass
    for side in video_stream.get("side_data_list") or []:
        if side.get("side_data_type") == "Display Matrix":
            rot = side.get("rotation")
            if rot is not None:
                try:
                    return int(float(rot))
                except (TypeError, ValueError):
                    pass
    return 0


def probe_video(path: Path, *, timeout_seconds: int = 120) -> VideoStreamInfo:
    if not path.is_file():
        raise FileNotFoundError(path)

    settings = get_settings()
    args = [
        settings.ffprobe_bin,
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(path),
    ]
    result = run_command(args, timeout_seconds=timeout_seconds)
    if result.returncode != 0:
        raise FFmpegError("ffprobe failed", result=result)

    data = json.loads(result.stdout or "{}")
    video_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    if not video_stream:
        raise FFmpegError("no video stream found", result=result)

    duration = float(data.get("format", {}).get("duration") or 0.0)
    if duration <= 0:
        duration = float(video_stream.get("duration") or 0.0)

    fps = _parse_fps(video_stream.get("avg_frame_rate") or video_stream.get("r_frame_rate") or "0/1")
    has_audio = any(s.get("codec_type") == "audio" for s in data.get("streams", []))

    return VideoStreamInfo(
        width=int(video_stream.get("width") or 0),
        height=int(video_stream.get("height") or 0),
        fps=fps,
        duration=duration,
        codec=video_stream.get("codec_name"),
        has_audio=has_audio,
        rotation_degrees=_parse_rotation_degrees(video_stream),
    )


def _parse_fps(value: str) -> float:
    if "/" in value:
        num, den = value.split("/", 1)
        den_f = float(den)
        if den_f == 0:
            return 0.0
        return float(num) / den_f
    return float(value or 0.0)