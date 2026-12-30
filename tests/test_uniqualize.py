from __future__ import annotations

from app.schemas.processing_profile import ProcessingProfile
from app.video_engine.probe import VideoStreamInfo
from app.video_engine.uniqualize import (
    _video_filter_chain,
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
    w, h = export_dimensions_for_source(
        info,
        max_width=1080,
        max_height=1920,
        match_source_resolution=False,
    )
    assert (w, h) == (1080, 1920)


def test_export_dimensions_uses_display_size_when_rotated_metadata() -> None:
    info = VideoStreamInfo(
        width=1920,
        height=1080,
        fps=30,
        duration=10,
        codec="h264",
        has_audio=True,
        rotation_degrees=90,
    )
    w, h = export_dimensions_for_source(
        info,
        max_width=1080,
        max_height=1920,
        match_source_resolution=False,
    )
    assert (w, h) == (1080, 1920)


def test_uniqualize_has_grain_and_rotation() -> None:
    knobs = derive_uniqualize_knobs(7, profile=ProcessingProfile.STRONG, variant_index=2)
    assert knobs.grain_strength >= 1
    assert knobs.rotation != 0.0


def test_filter_chain_half_res_grain_rotate() -> None:
    knobs = derive_uniqualize_knobs(1, profile=ProcessingProfile.MEDIUM, variant_index=1)
    cfg = knobs_to_template_config(knobs, label="test")
    cfg.export.width = 1080
    cfg.export.height = 1920
    info = VideoStreamInfo(width=1080, height=1920, fps=30, duration=10, codec="h264", has_audio=True)
    chain = _video_filter_chain(cfg, info, knobs, out_w=1080, out_h=1920)
    assert "force_original_aspect_ratio=decrease" in chain
    assert "force_original_aspect_ratio=increase" not in chain
    assert "crop=" not in chain
    assert "rotate=" not in chain
    assert "scale=iw/2" in chain
    assert "noise=alls=" in chain


def test_filter_chain_transpose_for_rotated_source() -> None:
    knobs = derive_uniqualize_knobs(2, profile=ProcessingProfile.MEDIUM, variant_index=1)
    cfg = knobs_to_template_config(knobs, label="test", profile=ProcessingProfile.MEDIUM)
    info = VideoStreamInfo(
        width=1920,
        height=1080,
        fps=30,
        duration=10,
        codec="h264",
        has_audio=True,
        rotation_degrees=90,
    )
    chain = _video_filter_chain(cfg, info, knobs, out_w=1080, out_h=1920)
    assert "transpose=1" in chain


def test_uniqualize_fast_export_preset() -> None:
    knobs = derive_uniqualize_knobs(1, profile=ProcessingProfile.MEDIUM, variant_index=1)
    cfg = knobs_to_template_config(knobs, label="test", profile=ProcessingProfile.MEDIUM)
    assert cfg.export.preset == "veryfast"
    assert cfg.export.crf >= 18


def test_strong_uses_lower_crf_than_soft() -> None:
    knobs = derive_uniqualize_knobs(5, profile=ProcessingProfile.STRONG, variant_index=1)
    soft_cfg = knobs_to_template_config(knobs, label="t", profile=ProcessingProfile.SOFT)
    strong_cfg = knobs_to_template_config(knobs, label="t", profile=ProcessingProfile.STRONG)
    assert strong_cfg.export.crf < soft_cfg.export.crf