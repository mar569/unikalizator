from __future__ import annotations

import logging
import shutil
import time
from pathlib import Path

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def cleanup_temp_files(*, dry_run: bool = False) -> int:
    """Remove stale files from storage/temp only (never output/input)."""
    settings = get_settings()
    temp_root = settings.temp_dir
    if not temp_root.is_dir():
        return 0

    max_age = settings.storage_temp_max_age_hours * 3600
    now = time.time()
    removed = 0

    for path in temp_root.rglob("*"):
        if not path.is_file():
            continue
        age = now - path.stat().st_mtime
        if age < max_age:
            continue
        if dry_run:
            logger.info("Would remove temp file %s", path)
        else:
            path.unlink(missing_ok=True)
            removed += 1

    for directory in sorted(temp_root.rglob("*"), reverse=True):
        if directory.is_dir() and not any(directory.iterdir()):
            if dry_run:
                logger.info("Would remove empty dir %s", directory)
            else:
                directory.rmdir()
    return removed


def check_disk_space() -> dict[str, float | bool]:
    settings = get_settings()
    usage = shutil.disk_usage(settings.storage_path)
    free_gb = usage.free / (1024**3)
    return {
        "free_gb": round(free_gb, 2),
        "ok": free_gb >= settings.storage_min_free_gb,
        "path": str(settings.storage_path),
    }