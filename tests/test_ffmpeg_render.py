from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from app.core.config import get_settings
from app.schemas.template import default_template_config
from app.video_engine.exporter import render_variant


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
def test_render_short_clip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    source = tmp_path / "src.mp4"
    output = tmp_path / "out.mp4"

    from app.core.ffmpeg import run_command

    run_command(
        [
            settings.ffmpeg_bin,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=size=1280x720:rate=30",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=1000:duration=2",
            "-t",
            "2",
            "-shortest",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(source),
        ],
        timeout_seconds=120,
    )

    cfg = default_template_config("Test render")
    cfg.text.title.enabled = False
    cfg.text.subtitle.enabled = False
    info, report = render_variant(source, output, cfg, timeout_seconds=180)
    assert output.is_file()
    assert info.width == 1080
    assert info.height == 1920
    assert report.sha256
    assert report.video_filters


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
def test_render_video_without_audio(tmp_path: Path) -> None:
    settings = get_settings()
    source = tmp_path / "silent.mp4"
    output = tmp_path / "silent_out.mp4"

    from app.core.ffmpeg import run_command

    run_command(
        [
            settings.ffmpeg_bin,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=size=720x1280:rate=30",
            "-t",
            "2",
            "-an",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(source),
        ],
        timeout_seconds=120,
    )

    cfg = default_template_config("Silent")
    cfg.text.title.enabled = False
    cfg.text.subtitle.enabled = False
    info, _report = render_variant(source, output, cfg, timeout_seconds=180)
    assert output.is_file()
    assert info.width == 1080
    assert info.height == 1920