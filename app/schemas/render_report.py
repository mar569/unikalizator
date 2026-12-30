from __future__ import annotations

from pydantic import BaseModel, Field


class VideoProbeSummary(BaseModel):
    width: int
    height: int
    fps: float
    duration: float
    codec: str | None = None
    has_audio: bool = False


class EncodeSummary(BaseModel):
    video_codec: str
    audio_codec: str
    crf: int | None = None
    video_bitrate_kbps: int | None = None
    preset: str
    fps: int
    pixel_format: str


class VariantRenderReport(BaseModel):
    variant_number: int
    label: str
    status: str = "pending"
    error: str | None = None
    output_path: str | None = None
    source: VideoProbeSummary | None = None
    output: VideoProbeSummary | None = None
    video_filters: list[str] = Field(default_factory=list)
    audio_filters: str | None = None
    encode: EncodeSummary | None = None
    render_time_seconds: float | None = None
    file_size_bytes: int | None = None
    sha256: str | None = None
    ffmpeg_command_summary: str | None = None


class ProcessingReport(BaseModel):
    job_id: int
    source_file: str
    template_name: str | None = None
    variants: list[VariantRenderReport] = Field(default_factory=list)
    total_render_time_seconds: float = 0.0