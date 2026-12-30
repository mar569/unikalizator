from __future__ import annotations

from app.schemas.template import AspectRatio, VideoSettings
from app.video_engine.crop import build_scale_crop_filter, target_dimensions
from app.video_engine.probe import VideoStreamInfo


def test_target_dimensions() -> None:
    assert target_dimensions(AspectRatio.R9_16, 1080, 1920) == (1080, 1920)
    assert target_dimensions(AspectRatio.R4_5, 1080, 1920)[0] == 1080


def test_build_scale_crop_filter() -> None:
    video = VideoSettings()
    info = VideoStreamInfo(1920, 1080, 30.0, 10.0, "h264", True)
    filt = build_scale_crop_filter(video, info, 1080, 1920)
    assert "scale=" in filt
    assert "crop=" in filt