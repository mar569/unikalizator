from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class AspectRatio(StrEnum):
    R9_16 = "9:16"
    R4_5 = "4:5"
    R1_1 = "1:1"
    R16_9 = "16:9"


class TextPosition(StrEnum):
    TOP = "top"
    CENTER = "center"
    BOTTOM = "bottom"


class ColorPreset(StrEnum):
    NONE = "none"
    WARM = "warm"
    COOL = "cool"
    CINEMATIC = "cinematic"
    VIBRANT = "vibrant"


class VideoSettings(BaseModel):
    aspect_ratio: AspectRatio = AspectRatio.R9_16
    crop_x: float = Field(default=0.0, ge=-1.0, le=1.0)
    crop_y: float = Field(default=0.0, ge=-1.0, le=1.0)
    scale: float = Field(default=1.0, ge=0.5, le=3.0)
    rotation: float = Field(default=0.0, ge=-45.0, le=45.0)
    playback_speed: float = Field(default=1.0, ge=0.5, le=2.0)
    trim_start_seconds: float = Field(default=0.0, ge=0.0)
    trim_end_seconds: float | None = Field(default=None, ge=0.0)
    intro_enabled: bool = False
    intro_duration_seconds: float = Field(default=1.0, ge=0.0, le=5.0)
    outro_enabled: bool = False
    outro_duration_seconds: float = Field(default=1.0, ge=0.0, le=5.0)


class ColorSettings(BaseModel):
    brightness: float = Field(default=0.0, ge=-1.0, le=1.0)
    contrast: float = Field(default=1.0, ge=0.5, le=2.0)
    saturation: float = Field(default=1.0, ge=0.0, le=3.0)
    gamma: float = Field(default=1.0, ge=0.5, le=2.0)
    temperature: float = Field(default=0.0, ge=-1.0, le=1.0)
    hue: float = Field(default=0.0, ge=-180.0, le=180.0)
    sharpness: float = Field(default=0.0, ge=0.0, le=2.0)
    blur: float = Field(default=0.0, ge=0.0, le=10.0)
    preset: ColorPreset = ColorPreset.NONE
    preset_intensity: float = Field(default=0.5, ge=0.0, le=1.0)


class AudioSettings(BaseModel):
    original_volume: float = Field(default=1.0, ge=0.0, le=2.0)
    mute_original: bool = False
    extra_audio_path: str | None = None
    extra_volume: float = Field(default=0.5, ge=0.0, le=2.0)
    fade_in_seconds: float = Field(default=0.0, ge=0.0, le=10.0)
    fade_out_seconds: float = Field(default=0.0, ge=0.0, le=10.0)


class TextOverlay(BaseModel):
    text: str = Field(default="", max_length=500)
    enabled: bool = False
    font: str = "Arial"
    font_size: int = Field(default=48, ge=12, le=120)
    color: str = "#FFFFFF"
    outline_color: str = "#000000"
    outline_width: int = Field(default=2, ge=0, le=10)
    position: TextPosition = TextPosition.BOTTOM
    align: Literal["left", "center", "right"] = "center"
    margin_y: int = Field(default=80, ge=0, le=400)
    start_seconds: float = Field(default=0.0, ge=0.0)
    duration_seconds: float | None = Field(default=None, ge=0.1)


class TextSettings(BaseModel):
    title: TextOverlay = Field(default_factory=TextOverlay)
    subtitle: TextOverlay = Field(default_factory=TextOverlay)
    captions_enabled: bool = False
    captions_srt_path: str | None = None


class GraphicElement(BaseModel):
    asset_path: str | None = None
    enabled: bool = False
    x: float = Field(default=0.85, ge=0.0, le=1.0)
    y: float = Field(default=0.05, ge=0.0, le=1.0)
    scale: float = Field(default=0.15, ge=0.01, le=1.0)
    opacity: float = Field(default=1.0, ge=0.0, le=1.0)
    start_seconds: float = Field(default=0.0, ge=0.0)
    duration_seconds: float | None = None


class GraphicsSettings(BaseModel):
    logo: GraphicElement = Field(default_factory=GraphicElement)
    watermark: GraphicElement = Field(default_factory=GraphicElement)
    frame_enabled: bool = False
    frame_width: int = Field(default=4, ge=0, le=40)
    frame_color: str = "#FFFFFF"


class ExportSettings(BaseModel):
    width: int = Field(default=1080, ge=320, le=3840)
    height: int = Field(default=1920, ge=320, le=3840)
    fps: int = Field(default=30, ge=15, le=60)
    match_source_fps: bool = Field(
        default=True,
        description="Сохранять частоту кадров исходника (в пределах 15–60), иначе — fps",
    )
    video_codec: str = "libx264"
    audio_codec: str = "aac"
    crf: int = Field(default=18, ge=15, le=35)
    video_bitrate_kbps: int | None = Field(default=None, ge=500, le=50000)
    audio_bitrate_kbps: int = Field(default=256, ge=64, le=320)
    preset: str = Field(default="medium")
    x264_params: str | None = Field(
        default=None,
        description="Доп. параметры libx264 (-x264-params), только уникализация",
    )
    pixel_format: str = "yuv420p"
    faststart: bool = True
    format: str = "mp4"

    @field_validator("video_codec")
    @classmethod
    def _video_codec(cls, value: str) -> str:
        allowed = {"libx264", "libx265"}
        if value not in allowed:
            raise ValueError(f"unsupported video codec: {value}")
        return value


class TemplateConfig(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    version: int = Field(default=1, ge=1)
    video: VideoSettings = Field(default_factory=VideoSettings)
    color: ColorSettings = Field(default_factory=ColorSettings)
    audio: AudioSettings = Field(default_factory=AudioSettings)
    text: TextSettings = Field(default_factory=TextSettings)
    graphics: GraphicsSettings = Field(default_factory=GraphicsSettings)
    export: ExportSettings = Field(default_factory=ExportSettings)

    @model_validator(mode="after")
    def _trim_consistency(self) -> TemplateConfig:
        if self.video.trim_end_seconds is not None and self.video.trim_end_seconds <= self.video.trim_start_seconds:
            raise ValueError("trim_end_seconds must be greater than trim_start_seconds")
        return self

    def model_dump_json_compatible(self) -> dict:
        return self.model_dump(mode="json")


def default_template_config(name: str = "Базовый шаблон") -> TemplateConfig:
    cfg = TemplateConfig(name=name)
    cfg.text.title.enabled = True
    cfg.text.title.text = name
    return cfg