from __future__ import annotations

import time
from pathlib import Path

from app.core.config import get_settings
from app.core.ffmpeg import FFmpegError, run_command
from app.schemas.render_report import EncodeSummary, VariantRenderReport
from app.schemas.template import ExportSettings, TemplateConfig
from app.video_engine.analytics import file_sha256, probe_summary
from app.video_engine.pipeline_builder import (
    build_encode_args,
    build_pipeline,
    resolve_output_fps,
)
from app.video_engine.probe import VideoStreamInfo, probe_video


def render_variant(
    source: Path,
    output: Path,
    config: TemplateConfig,
    *,
    variant_number: int = 1,
    label: str = "",
    timeout_seconds: int | None = None,
) -> tuple[VideoStreamInfo, VariantRenderReport]:
    settings = get_settings()
    if timeout_seconds is None:
        timeout_seconds = settings.ffmpeg_render_timeout_seconds

    t0 = time.perf_counter()
    source_info = probe_video(source)
    source_summary = probe_summary(source)
    output.parent.mkdir(parents=True, exist_ok=True)

    export = config.export
    duration = _effective_duration(source_info.duration, config)
    font_dir = settings.project_root / "fonts"

    built = build_pipeline(
        config,
        source_info,
        export_width=export.width,
        export_height=export.height,
        effective_duration=duration,
        font_dir=font_dir,
    )

    output_fps = resolve_output_fps(export, source_info)
    encode_args = build_encode_args(export, output_fps=output_fps)
    encode_summary = EncodeSummary(
        video_codec=export.video_codec,
        audio_codec=export.audio_codec,
        crf=None if export.video_bitrate_kbps else export.crf,
        video_bitrate_kbps=export.video_bitrate_kbps,
        preset=export.preset,
        fps=output_fps,
        pixel_format=export.pixel_format,
    )

    args: list[str] = [settings.ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error"]
    trim_start = config.video.trim_start_seconds
    if trim_start > 0:
        args.extend(["-ss", str(trim_start)])

    args.extend(["-i", str(source)])
    for overlay in built.overlay_inputs:
        args.extend(["-i", str(overlay.path)])

    video_map = _attach_video_filters(args, built)

    has_source_audio = source_info.has_audio

    if config.audio.mute_original and not _has_extra_audio(config):
        args.append("-an")
    elif not has_source_audio and not _has_extra_audio(config):
        args.append("-an")
    else:
        audio_filter = built.audio_filter
        if audio_filter and config.video.playback_speed != 1.0:
            tempo = min(2.0, max(0.5, config.video.playback_speed))
            audio_filter += f",atempo={tempo}"
        if audio_filter:
            args.extend(["-af", audio_filter])
        if video_map != "filter_complex":
            args.extend(["-map", "0:v:0"])
        args.extend(["-map", "0:a?"])

    if config.video.trim_end_seconds:
        end = config.video.trim_end_seconds - trim_start
        args.extend(["-t", str(max(0.1, end))])

    args.extend(encode_args)
    encode_audio = (
        not config.audio.mute_original
        and has_source_audio
        and "-an" not in args
    )
    if encode_audio:
        args.extend(["-c:a", export.audio_codec, "-b:a", f"{export.audio_bitrate_kbps}k"])

    args.append(str(output))

    result = run_command(args, timeout_seconds=timeout_seconds)
    if result.returncode != 0:
        raise FFmpegError(
            f"ffmpeg encoding failed: {result.stderr[-2000:]}",
            result=result,
        )

    if not output.is_file() or output.stat().st_size == 0:
        raise FFmpegError("output file missing or empty")

    out_info = probe_video(output)
    _validate_output(out_info, export, config)

    elapsed = time.perf_counter() - t0
    report = VariantRenderReport(
        variant_number=variant_number,
        label=label,
        status="ready",
        output_path=str(output),
        source=source_summary,
        output=probe_summary(output),
        video_filters=built.video_filters.copy(),
        audio_filters=built.audio_filter,
        encode=encode_summary,
        render_time_seconds=round(elapsed, 3),
        file_size_bytes=output.stat().st_size,
        sha256=file_sha256(output),
        ffmpeg_command_summary=_summarize_command(args, video_map),
    )
    return out_info, report


def _attach_video_filters(args: list[str], built) -> str:
    if not built.needs_filter_complex:
        args.extend(["-vf", built.video_filter_chain])
        return "vf"

    parts: list[str] = []
    base_chain = built.video_filter_chain or "null"
    parts.append(f"[0:v]{base_chain}[vbase]")
    last = "vbase"
    for idx, overlay in enumerate(built.overlay_inputs, start=1):
        in_label = f"v{idx}"
        out_label = f"vout{idx}"
        alpha = max(0.0, min(1.0, overlay.opacity))
        parts.append(f"[{idx}:v]format=rgba,colorchannelmixer=aa={alpha}[{in_label}]")
        parts.append(f"[{last}][{in_label}]overlay={overlay.x}:{overlay.y}:format=auto[{out_label}]")
        last = out_label
    parts.append(f"[{last}]format=yuv420p[vfinal]")
    args.extend(["-filter_complex", ";".join(parts)])
    args.extend(["-map", "[vfinal]"])
    return "filter_complex"


def _summarize_command(args: list[str], mode: str) -> str:
    safe = []
    for arg in args:
        if len(arg) > 120:
            safe.append(arg[:120] + "…")
        else:
            safe.append(arg)
    return f"mode={mode} " + " ".join(safe[:40])


def _has_extra_audio(config: TemplateConfig) -> bool:
    path = config.audio.extra_audio_path
    return bool(path and Path(path).is_file())


def _effective_duration(source_duration: float, config: TemplateConfig) -> float:
    start = config.video.trim_start_seconds
    end = config.video.trim_end_seconds or source_duration
    duration = max(0.0, end - start)
    if config.video.playback_speed > 0:
        duration /= config.video.playback_speed
    return duration


def _validate_output(
    info: VideoStreamInfo,
    export: ExportSettings,
    config: TemplateConfig,
) -> None:
    from app.video_engine.crop import target_dimensions

    expected_w, expected_h = target_dimensions(
        config.video.aspect_ratio,
        export.width,
        export.height,
    )
    if info.width != expected_w or info.height != expected_h:
        raise FFmpegError(
            f"unexpected resolution {info.width}x{info.height}, expected {expected_w}x{expected_h}"
        )
    if info.duration <= 0:
        raise FFmpegError("output duration invalid")