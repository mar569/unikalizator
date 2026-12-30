from __future__ import annotations

from pydantic import BaseModel, Field


class UniqualizeKnobs(BaseModel):
    """Детерминированные сдвиги по seed (job + variant) — новый файл, та же суть ролика."""

    playback_speed: float = Field(ge=0.97, le=1.03)
    crop_x: float = Field(ge=-0.08, le=0.08)
    crop_y: float = Field(ge=-0.08, le=0.08)
    scale: float = Field(ge=1.0, le=1.06)
    rotation: float = Field(ge=-1.2, le=1.2)
    hue: float = Field(ge=-8.0, le=8.0)
    saturation: float = Field(ge=0.94, le=1.12)
    brightness: float = Field(ge=-0.02, le=0.06)
    contrast: float = Field(ge=0.98, le=1.1)
    gamma: float = Field(ge=0.98, le=1.05)
    grain_strength: int = Field(ge=0, le=8)
    audio_volume: float = Field(ge=0.92, le=1.06)
    audio_highpass_hz: int = Field(ge=0, le=120)
    strip_metadata: bool = True
    seed: int = 0