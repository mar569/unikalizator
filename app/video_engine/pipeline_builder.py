from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from app.schemas.template import ExportSettings, TemplateConfig
from app.video_engine.audio import build_audio_filter
from app.video_engine.crop import build_scale_crop_filter
from app.video_engine.filters import build_color_filter
from app.video_engine.graphics import OverlayInput, collect_overlays, frame_drawbox_filter
from app.video_engine.probe import VideoStreamInfo
from app.video_engine.subtitles import build_drawtext_filters, build_subtitles_filter


@dataclass(slots=True)
class BuiltPipeline:
    video_filters: list[str] = field(default_factory=list)
    overlay_inputs: list[OverlayInput] = field(default_factory=list)
    audio_filter: str | None = None
    needs_filter_complex: bool = False

    @property
    def video_filter_chain(self) -> str:
        return ",".join(self.video_filters)


def build_pipeline(
    config: TemplateConfig,
    source_info: VideoStreamInfo,
    *,
    export_width: int,
    export_height: int,
    effective_duration: float,
    font_dir: Path | None,
) -> BuiltPipeline:
    export = config.export
    built = BuiltPipeline()

    built.video_filters.append(
        build_scale_crop_filter(config.video, source_info, export.width, export.height)
    )

    color = build_color_filter(config.color)
    if color:
        built.video_filters.append(color)

    if config.video.intro_enabled and config.video.intro_duration_seconds > 0:
        built.video_filters.append(f"fade=t=in:st=0:d={config.video.intro_duration_seconds}")

    if config.video.outro_enabled and config.video.outro_duration_seconds > 0 and effective_duration > 0:
        st = max(0.0, effective_duration - config.video.outro_duration_seconds)
        built.video_filters.append(f"fade=t=out:st={st}:d={config.video.outro_duration_seconds}")

    srt = build_subtitles_filter(config.text)
    if srt:
        built.video_filters.append(srt)

    built.video_filters.extend(build_drawtext_filters(config.text, font_dir=font_dir))

    frame = frame_drawbox_filter(config.graphics, export.width, export.height)
    if frame:
        built.video_filters.append(frame)

    for overlay in collect_overlays(config.graphics, width=export.width, height=export.height):
        built.overlay_inputs.append(overlay)
        built.needs_filter_complex = True

    if config.video.playback_speed != 1.0:
        built.video_filters.append(f"setpts=PTS/{config.video.playback_speed}")

    built.audio_filter = build_audio_filter(config.audio, duration=effective_duration)
    return built


def resolve_output_fps(export: ExportSettings, source_info: VideoStreamInfo) -> int:
    if export.match_source_fps and source_info.fps > 0:
        return int(max(15, min(60, round(source_info.fps))))
    return export.fps


def build_encode_args(export: ExportSettings, *, output_fps: int | None = None) -> list[str]:
    fps = output_fps if output_fps is not None else export.fps
    args = [
        "-c:v",
        export.video_codec,
        "-preset",
        export.preset,
        "-pix_fmt",
        export.pixel_format,
        "-r",
        str(fps),
    ]
    if export.video_bitrate_kbps:
        br = export.video_bitrate_kbps
        args.extend(["-b:v", f"{br}k", "-maxrate", f"{int(br * 1.2)}k", "-bufsize", f"{br * 2}k"])
    else:
        args.extend(["-crf", str(export.crf)])
    if export.faststart:
        args.append("-movflags")
        args.append("+faststart")
    return args