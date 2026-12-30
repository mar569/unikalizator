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
    ProcessingProfile.STRONG: "Сильная — больше отличий для алгоритмов",
}