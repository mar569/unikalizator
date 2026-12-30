from __future__ import annotations


def parse_admin_ids(raw: str) -> frozenset[int]:
    """Parse comma- or space-separated Telegram user IDs."""
    if not raw or not raw.strip():
        return frozenset()

    ids: set[int] = set()
    for part in raw.replace(",", " ").split():
        part = part.strip()
        if not part:
            continue
        ids.add(int(part))
    return frozenset(ids)


def is_telegram_admin(telegram_id: int, allowed_ids: frozenset[int]) -> bool:
    if not allowed_ids:
        return False
    return telegram_id in allowed_ids


def resolve_safe_path(base: str | bytes, user_segment: str) -> str | None:
    """
    Join base directory with a user-controlled segment, rejecting path traversal.
    Returns normalized path string or None if unsafe.
    """
    import os

    if not user_segment or user_segment in (".", ".."):
        return None
    if "/" in user_segment or "\\" in user_segment or "\x00" in user_segment:
        return None

    base_real = os.path.realpath(base)
    candidate = os.path.realpath(os.path.join(base_real, user_segment))
    if not candidate.startswith(base_real + os.sep) and candidate != base_real:
        return None
    return candidate