from __future__ import annotations

from enum import StrEnum


class ProcessingProfile(StrEnum):
    UNIQUALIZE = "uniqualize"
    SOFT = "soft"
    MEDIUM = "medium"
    STRONG = "strong"


PROFILE_LABELS: dict[ProcessingProfile, str] = {
    ProcessingProfile.UNIQUALIZE: "⚡ Уникализация Pro (рекомендуется)",
    ProcessingProfile.SOFT: "Soft — лёгкая уникализация",
    ProcessingProfile.MEDIUM: "Medium — стандарт",
    ProcessingProfile.STRONG: "Strong — максимум отличий",
}