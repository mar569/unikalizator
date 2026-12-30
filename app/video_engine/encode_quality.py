from __future__ import annotations

from app.core.config import Settings
from app.schemas.processing_profile import PROFILE_CRF_DELTA, ProcessingProfile

_PRESET_LADDER: tuple[str, ...] = (
    "ultrafast",
    "superfast",
    "veryfast",
    "faster",
    "fast",
    "medium",
    "slow",
)


def _bump_x264_preset(preset: str, *, steps: int = 1) -> str:
    name = preset.lower().strip()
    if name not in _PRESET_LADDER:
        return preset
    idx = min(len(_PRESET_LADDER) - 1, _PRESET_LADDER.index(name) + steps)
    return _PRESET_LADDER[idx]


def resolve_uniqualize_encode(
    settings: Settings,
    profile: ProcessingProfile,
) -> tuple[int, str, str | None, int]:
    """CRF, x264 preset, optional -x264-params, audio kbps."""
    crf = settings.uniqualize_crf + PROFILE_CRF_DELTA.get(profile, 0)
    preset = settings.uniqualize_ffmpeg_preset
    x264_params: str | None = None
    audio_kbps = settings.uniqualize_audio_bitrate_kbps

    if settings.uniqualize_quality_mode == "high":
        crf = max(18, crf - 1)
        preset = _bump_x264_preset(preset, steps=1)
        x264_params = "ref=4:aq-mode=3:me=hex:subme=6:trellis=1"
        audio_kbps = max(audio_kbps, 192)

    crf = int(max(18, min(28, crf)))
    return crf, preset, x264_params, audio_kbps


def scale_filter_flags(settings: Settings) -> str:
    if settings.uniqualize_quality_mode == "high":
        return "lanczos"
    return "fast_bilinear"