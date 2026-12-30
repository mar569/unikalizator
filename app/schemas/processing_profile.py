from __future__ import annotations

from enum import StrEnum


class ProcessingProfile(StrEnum):
    SOFT = "soft"
    MEDIUM = "medium"
    STRONG = "strong"


PROFILE_LABELS: dict[ProcessingProfile, str] = {
    ProcessingProfile.SOFT: "Soft — лёгкая обработка",
    ProcessingProfile.MEDIUM: "Medium — умеренная",
    ProcessingProfile.STRONG: "Strong — выраженная",
}