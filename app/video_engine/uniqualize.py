from __future__ import annotations

import logging
import random
import time
from collections.abc import Callable
from pathlib import Path

from app.core.config import get_settings
from app.core.ffmpeg import FFmpegError, run_command
from app.schemas.processing_profile import ProcessingProfile
from app.video_engine.encode_quality import resolve_uniqualize_encode, scale_filter_flags
from app.schemas.render_report import EncodeSummary, VariantRenderReport
from app.schemas.template import ColorPreset, TemplateConfig, default_template_config
from app.schemas.uniqualize import UniqualizeKnobs
from app.video_engine.analytics import file_sha256, probe_summary
from app.video_engine.aspect_geometry import (
    export_size_preserving_aspect,
    validate_uniqualize_geometry,
)
from app.video_engine.filters import build_color_filter
from app.video_engine.probe import VideoStreamInfo, probe_video

logger = logging.getLogger(__name__)


def export_dimensions_for_source(
    source: VideoStreamInfo,
    *,
    max_width: int,
    max_height: int,
    match_source_resolution: bool = True,
) -> tuple[int, int]:
    """Совместимость для тестов; логика в aspect_geometry."""
    return export_size_preserving_aspect(
        source,
        max_width=max_width,
        max_height=max_height,
        match_source_resolution=match_source_resolution,
    )


def metadata_rotation_filters(rotation_degrees: int) -> list[str]:
    """Поворот из метаданных исходника (с -noautorotate на входе)."""
    r = int(rotation_degrees) % 360
    if r == 0:
        return []
    if r == 90:
        return ["transpose=1"]
    if r == 270:
        return ["transpose=2"]
    if r == 180:
        return ["hflip", "vflip"]
    logger.warning("unsupported rotation metadata %s, skipping transpose", rotation_degrees)
    return []


def _fit_frame_without_crop(out_w: int, out_h: int, scale_flags: str) -> str:
    """Пропорциональный scale + pad; запрещено независимое растягивание ширины/высоты."""
    return (
        f"scale={out_w}:{out_h}:force_original_aspect_ratio=decrease:flags={scale_flags},"
        f"pad={out_w}:{out_h}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1"
    )


def derive_uniqualize_knobs(
    seed: int,
    *,
    profile: ProcessingProfile,
    variant_index: int,
) -> UniqualizeKnobs:
    rng = random.Random(seed)
    if profile == ProcessingProfile.SOFT:
        visual_tier = 0.55
        signal_tier = 0.55
    elif profile == ProcessingProfile.MEDIUM:
        visual_tier = 1.0
        signal_tier = 1.0
    else:
        # Сильная: больше «сигнала» для алгоритмов (зерно/звук), цвет почти как стандарт.
        visual_tier = 1.02
        signal_tier = 1.2

    vj = 1.0 + (variant_index - 1) * 0.12
    spread_visual = visual_tier * vj
    spread_signal = signal_tier * vj

    return UniqualizeKnobs(
        seed=seed,
        playback_speed=round(1.0 + rng.uniform(-0.008, 0.008) * spread_signal, 4),
        crop_x=round(rng.uniform(-0.045, 0.045) * spread_visual, 4),
        crop_y=round(rng.uniform(-0.04, 0.04) * spread_visual, 4),
        scale=round(1.0 + rng.uniform(0.01, 0.045) * spread_visual, 4),
        rotation=round(rng.uniform(-0.8, 0.8) * spread_visual, 3),
        hue=round(rng.uniform(-5.5, 5.5) * spread_visual, 2),
        saturation=round(1.0 + rng.uniform(-0.04, 0.08) * spread_visual, 4),
        brightness=round(min(0.06, rng.uniform(0.01, 0.045) * spread_visual), 4),
        contrast=round(1.0 + rng.uniform(0.0, 0.06) * spread_visual, 4),
        gamma=round(1.0 + rng.uniform(0.0, 0.03) * spread_visual, 4),
        grain_strength=int(min(8, max(1, rng.randint(2, 5) * signal_tier))),
        audio_volume=round(1.0 + rng.uniform(-0.04, 0.03) * spread_signal, 4),
        audio_highpass_hz=35 if signal_tier > 0.7 else 0,
        strip_metadata=True,
    )


def knobs_to_template_config(
    knobs: UniqualizeKnobs,
    *,
    label: str,
    profile: ProcessingProfile = ProcessingProfile.MEDIUM,
) -> TemplateConfig:
    settings = get_settings()
    cfg = default_template_config(name=label)
    cfg.text.title.enabled = False
    cfg.text.subtitle.enabled = False
    cfg.video.intro_enabled = False
    cfg.video.outro_enabled = False
    cfg.graphics.frame_enabled = False
    cfg.video.crop_x = knobs.crop_x
    cfg.video.crop_y = knobs.crop_y
    cfg.video.scale = knobs.scale
    cfg.video.rotation = knobs.rotation
    cfg.video.playback_speed = knobs.playback_speed
    cfg.color.brightness = knobs.brightness
    cfg.color.contrast = knobs.contrast
    cfg.color.saturation = knobs.saturation
    cfg.color.gamma = knobs.gamma
    cfg.color.hue = knobs.hue
    cfg.color.sharpness = 0.0 if profile == ProcessingProfile.SOFT else 0.05
    cfg.color.preset = ColorPreset.NONE
    crf, preset, x264_params, audio_kbps = resolve_uniqualize_encode(settings, profile)
    cfg.export.crf = crf
    cfg.export.preset = preset
    cfg.export.x264_params = x264_params
    cfg.export.audio_bitrate_kbps = audio_kbps
    cfg.audio.original_volume = knobs.audio_volume
    cfg.audio.fade_in_seconds = 0.08
    cfg.audio.fade_out_seconds = 0.12
    cfg.export.width = settings.default_output_width
    cfg.export.height = settings.default_output_height
    cfg.export.match_source_fps = True
    cfg.export.faststart = True
    return cfg


def _video_filter_chain(
    config: TemplateConfig,
    source_info: VideoStreamInfo,
    knobs: UniqualizeKnobs,
    *,
    out_w: int,
    out_h: int,
) -> str:
    scale_flags = scale_filter_flags(get_settings())
    filters: list[str] = []
    filters.extend(metadata_rotation_filters(source_info.rotation_degrees))
    filters.append(_fit_frame_without_crop(out_w, out_h, scale_flags))

    color = build_color_filter(config.color)
    if color:
        filters.append(color)

    if knobs.grain_strength > 0:
        filters.append("scale=iw/2:-2:flags=fast_bilinear")
        filters.append(f"noise=alls={knobs.grain_strength}:allf=t+u")
        filters.append(f"scale=iw*2:ih*2:flags={scale_flags}")

    if config.video.playback_speed != 1.0:
        filters.append(f"setpts=PTS/{config.video.playback_speed}")
    filters.append("setsar=1")
    filters.append("format=yuv420p")
    return ",".join(filters)


def _audio_filter_chain(config: TemplateConfig, knobs: UniqualizeKnobs) -> str | None:
    parts: list[str] = []
    if knobs.audio_highpass_hz > 0:
        parts.append(f"highpass=f={knobs.audio_highpass_hz}")
    if config.audio.original_volume != 1.0:
        parts.append(f"volume={config.audio.original_volume}")
    speed = config.video.playback_speed
    if speed != 1.0:
        tempo = min(2.0, max(0.5, speed))
        parts.append(f"atempo={tempo}")
    if config.audio.fade_in_seconds > 0:
        parts.append(f"afade=t=in:st=0:d={config.audio.fade_in_seconds}")
    if not parts:
        return None
    return ",".join(parts)


def render_uniqualize_variant(
    source: Path,
    output: Path,
    config: TemplateConfig,
    knobs: UniqualizeKnobs,
    *,
    variant_number: int = 1,
    label: str = "",
    timeout_seconds: int | None = None,
    encode_progress: Callable[[float], None] | None = None,
    max_duration_seconds: float | None = None,
) -> tuple[VideoStreamInfo, VariantRenderReport]:
    """Быстрый однопроходный рендер без overlay/drawtext — цель: минуты, не десятки минут."""
    settings = get_settings()
    if timeout_seconds is None:
        timeout_seconds = settings.ffmpeg_render_timeout_seconds

    t0 = time.perf_counter()
    source_info = probe_video(source)
    source_summary = probe_summary(source)
    output.parent.mkdir(parents=True, exist_ok=True)

    out_w, out_h = export_size_preserving_aspect(
        source_info,
        max_width=settings.uniqualize_max_output_width,
        max_height=settings.uniqualize_max_output_height,
        match_source_resolution=settings.uniqualize_match_source_resolution,
    )
    config.export.width = out_w
    config.export.height = out_h

    export = config.export
    vf = _video_filter_chain(config, source_info, knobs, out_w=out_w, out_h=out_h)
    af = _audio_filter_chain(config, knobs)
    fps = int(max(15, min(60, round(source_info.fps or export.fps))))

    args: list[str] = [
        settings.ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-threads",
        "0",
        "-noautorotate",
    ]
    if max_duration_seconds is not None and max_duration_seconds > 0:
        args.extend(["-t", str(max_duration_seconds)])
    args.extend(
        [
        "-i",
        str(source),
        ]
    )
    args.extend(["-vf", vf])
    if source_info.has_audio and af:
        args.extend(["-af", af])
        args.extend(["-map", "0:v:0", "-map", "0:a:0"])
    elif source_info.has_audio:
        args.extend(["-map", "0:v:0", "-map", "0:a:0"])
    else:
        args.extend(["-map", "0:v:0", "-an"])

    args.extend(
        [
            "-c:v",
            export.video_codec,
            "-preset",
            export.preset,
            "-crf",
            str(export.crf),
            "-pix_fmt",
            export.pixel_format,
            "-r",
            str(fps),
        ]
    )
    if export.x264_params:
        args.extend(["-x264-params", export.x264_params])
    if source_info.has_audio and "-an" not in args:
        args.extend(["-c:a", export.audio_codec, "-b:a", f"{export.audio_bitrate_kbps}k"])
    if export.faststart:
        args.extend(["-movflags", "+faststart"])
    if knobs.strip_metadata:
        args.extend(["-map_metadata", "-1", "-fflags", "+bitexact"])
        args.extend(["-metadata:s:v:0", "rotate=0"])
    args.append(str(output))

    duration = max(0.1, source_info.duration or 0.1)
    logger.info(
        "uniqualize ffmpeg start variant=%s duration=%.1fs %dx%d -> %dx%d",
        variant_number,
        duration,
        source_info.display_width,
        source_info.display_height,
        out_w,
        out_h,
    )

    result = run_command(
        args,
        timeout_seconds=timeout_seconds,
        progress_duration_seconds=duration,
        on_encode_progress=encode_progress,
    )
    if result.returncode != 0:
        raise FFmpegError(
            f"uniqualize ffmpeg failed: {result.stderr[-2000:]}",
            result=result,
        )
    if not output.is_file() or output.stat().st_size == 0:
        raise FFmpegError("uniqualize output empty")

    out_info = probe_video(output)
    validate_uniqualize_geometry(
        source_info,
        out_info,
        output,
        expected_width=out_w,
        expected_height=out_h,
    )
    elapsed = time.perf_counter() - t0

    encode = EncodeSummary(
        video_codec=export.video_codec,
        audio_codec=export.audio_codec,
        crf=export.crf,
        video_bitrate_kbps=None,
        preset=export.preset,
        fps=fps,
        pixel_format=export.pixel_format,
    )
    report = VariantRenderReport(
        variant_number=variant_number,
        label=label,
        status="ready",
        output_path=str(output),
        source=source_summary,
        output=probe_summary(output),
        video_filters=[vf],
        audio_filters=af,
        encode=encode,
        render_time_seconds=round(elapsed, 3),
        file_size_bytes=output.stat().st_size,
        sha256=file_sha256(output),
        ffmpeg_command_summary=f"uniqualize preset={export.preset} crf={export.crf}",
    )
    return out_info, report


def uses_fast_uniqualize_path(profile: ProcessingProfile | None) -> bool:
    """Шаблоны Advanced — отдельный медленный пайплайн; профили — всегда уникализация."""
    return profile is not None