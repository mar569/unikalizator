from __future__ import annotations

from app.schemas.template import ExportSettings
from app.video_engine.pipeline_builder import resolve_output_fps
from app.video_engine.probe import VideoStreamInfo


def test_resolve_output_fps_from_source() -> None:
    export = ExportSettings(match_source_fps=True, fps=30)
    source = VideoStreamInfo(
        width=1080,
        height=1920,
        fps=29.97,
        duration=60.0,
        codec="h264",
        has_audio=True,
    )
    assert resolve_output_fps(export, source) == 30


def test_resolve_output_fps_fixed() -> None:
    export = ExportSettings(match_source_fps=False, fps=25)
    source = VideoStreamInfo(1080, 1920, 60.0, 10.0, "h264", True)
    assert resolve_output_fps(export, source) == 25