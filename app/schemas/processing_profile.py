from __future__ import annotations

from enum import StrEnum


class ProcessingProfile(StrEnum):
    """Сила стандартной уникализации (один пайплайн FFmpeg под капотом)."""

    SOFT = "soft"
    MEDIUM = "medium"
    STRONG = "strong"


DEFAULT_PROCESSING_PROFILE = ProcessingProfile.MEDIUM

PROFILE_LABELS: dict[ProcessingProfile, str] = {
    ProcessingProfile.SOFT: "Мягкая — едва заметно глазу",
    ProcessingProfile.MEDIUM: "Стандарт — рекомендуется",
    ProcessingProfile.STRONG: "Сильная — больше отличий, без пережога картинки",
}

# Смещение CRF относительно UNIQUALIZE_CRF (меньше число = выше качество).
PROFILE_CRF_DELTA: dict[ProcessingProfile, int] = {
    ProcessingProfile.SOFT: 1,
    ProcessingProfile.MEDIUM: 0,
    ProcessingProfile.STRONG: -1,
}