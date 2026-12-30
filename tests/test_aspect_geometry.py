from __future__ import annotations

from pathlib import Path

import pytest

from app.core.config import get_settings
from app.schemas.processing_profile import ProcessingProfile
from app.video_engine.aspect_geometry import (
    aspect_ratio,
    export_size_preserving_aspect,
    validate_uniqualize_geometry,
)
from app.video_engine.probe import VideoStreamInfo, probe_video
from app.video_engine.uniqualize import (
    derive_uniqualize_knobs,
    export_dimensions_for_source,
    knobs_to_template_config,
    render_uniqualize_variant,
)


def test_export_1440x2560_capcut_sample_dimensions() -> None:
    info = VideoStreamInfo(
        width=1440,
        height=2560,
        fps=30,
        duration=55,
        codec="h264",
        has_audio=True,
        rotation_degrees=0,
    )
    w, h = export_size_preserving_aspect(
        info,
        max_width=1440,
        max_height=2560,
        match_source_resolution=True,
    )
    assert (w, h) == (1440, 2560)
    assert abs(aspect_ratio(w, h) - 9 / 16) < 0.001


def test_export_downscale_keeps_9_16() -> None:
    info = VideoStreamInfo(1440, 2560, 30, 10, "h264", True, 0)
    w, h = export_dimensions_for_source(
        info,
        max_width=1080,
        max_height=1920,
        match_source_resolution=False,
    )
    assert abs(aspect_ratio(w, h) - 9 / 16) < 0.004
    assert w <= 1080 and h <= 1920


SAMPLE = Path("assets/video9^16/сумку_оставилабы_тяжелыйлюкс.mp4")


def test_e2e_capcut_sample_geometry(tmp_path: Path) -> None:
    if not SAMPLE.is_file():
        pytest.skip("sample video missing")
    settings = get_settings()
    source_info = probe_video(SAMPLE)
    out_w, out_h = export_size_preserving_aspect(
        source_info,
        max_width=settings.uniqualize_max_output_width,
        max_height=settings.uniqualize_max_output_height,
        match_source_resolution=settings.uniqualize_match_source_resolution,
    )
    knobs = derive_uniqualize_knobs(99, profile=ProcessingProfile.MEDIUM, variant_index=1)
    cfg = knobs_to_template_config(knobs, label="aspect-test", profile=ProcessingProfile.MEDIUM)
    out = tmp_path / "out.mp4"
    render_uniqualize_variant(
        SAMPLE,
        out,
        cfg,
        knobs,
        variant_number=1,
        max_duration_seconds=4.0,
        timeout_seconds=120,
    )
    out_info = probe_video(out)
    validate_uniqualize_geometry(
        source_info,
        out_info,
        out,
        expected_width=out_w,
        expected_height=out_h,
    )
    assert abs(aspect_ratio(out_info.width, out_info.height) - 9 / 16) < 0.004