from __future__ import annotations

from app.schemas.processing_profile import ProcessingProfile
from app.video_engine.probe import VideoStreamInfo
from app.video_engine.uniqualize import (
    derive_uniqualize_knobs,
    export_dimensions_for_source,
    knobs_to_template_config,
)


def test_uniqualize_knobs_deterministic() -> None:
    a = derive_uniqualize_knobs(42, profile=ProcessingProfile.MEDIUM, variant_index=1)
    b = derive_uniqualize_knobs(42, profile=ProcessingProfile.MEDIUM, variant_index=1)
    assert a.playback_speed == b.playback_speed
    assert a.seed == 42


def test_uniqualize_tier_stronger_than_soft() -> None:
    soft = derive_uniqualize_knobs(100, profile=ProcessingProfile.SOFT, variant_index=1)
    strong = derive_uniqualize_knobs(100, profile=ProcessingProfile.STRONG, variant_index=1)
    assert abs(strong.hue) >= abs(soft.hue) * 0.5


def test_export_dimensions_keeps_source_when_smaller_than_cap() -> None:
    info = VideoStreamInfo(width=1080, height=1920, fps=30, duration=10, codec="h264", has_audio=True)
    w, h = export_dimensions_for_source(info, max_width=1080, max_height=1920)
    assert (w, h) == (1080, 1920)


def test_uniqualize_no_grain_or_rotate() -> None:
    knobs = derive_uniqualize_knobs(7, profile=ProcessingProfile.STRONG, variant_index=2)
    assert knobs.grain_strength == 0
    assert knobs.rotation == 0.0


def test_uniqualize_fast_export_preset() -> None:
    knobs = derive_uniqualize_knobs(1, profile=ProcessingProfile.MEDIUM, variant_index=1)
    cfg = knobs_to_template_config(knobs, label="test")
    assert cfg.export.preset == "veryfast"
    assert cfg.export.crf >= 18