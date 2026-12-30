from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path

from app.core.config import get_settings

logger = logging.getLogger(__name__)

DEFAULT_LOCAL_API_ROOT = Path("/var/lib/telegram-bot-api")


@dataclass(frozen=True)
class LocalBotApiVolumeStatus:
    configured: bool
    mount_path: Path
    mounted: bool
    readable: bool
    sample_entries: tuple[str, ...]
    detail: str

    @property
    def ok(self) -> bool:
        return self.configured and self.mounted and self.readable


def local_api_files_root() -> Path:
    settings = get_settings()
    if settings.telegram_local_files_root:
        return Path(settings.telegram_local_files_root)
    return DEFAULT_LOCAL_API_ROOT


def inspect_local_bot_api_volume() -> LocalBotApiVolumeStatus:
    settings = get_settings()
    root = local_api_files_root()
    configured = settings.uses_local_telegram_api

    if not configured:
        return LocalBotApiVolumeStatus(
            configured=False,
            mount_path=root,
            mounted=False,
            readable=False,
            sample_entries=(),
            detail="TELEGRAM_API_BASE_URL не задан (облачный режим, до ~20 MB).",
        )

    if not root.exists():
        return LocalBotApiVolumeStatus(
            configured=True,
            mount_path=root,
            mounted=False,
            readable=False,
            sample_entries=(),
            detail=f"Каталог {root} отсутствует — смонтируйте volume telegram_bot_api_data в bot.",
        )

    readable = os.access(root, os.R_OK | os.X_OK)
    sample: list[str] = []
    try:
        for entry in sorted(root.iterdir())[:5]:
            sample.append(entry.name)
    except OSError as exc:
        return LocalBotApiVolumeStatus(
            configured=True,
            mount_path=root,
            mounted=True,
            readable=False,
            sample_entries=(),
            detail=f"Не удалось прочитать {root}: {exc}",
        )

    if not readable:
        detail = (
            f"Нет прав на {root}. Перезапустите telegram-bot-api с "
            "scripts/telegram-bot-api-entrypoint.sh (uid 1000)."
        )
    elif not sample:
        detail = f"{root} пуст (нормально до первой загрузки файла в бот)."
    else:
        detail = f"{root} доступен, записей верхнего уровня: {len(sample)}+"

    return LocalBotApiVolumeStatus(
        configured=True,
        mount_path=root,
        mounted=True,
        readable=readable,
        sample_entries=tuple(sample),
        detail=detail,
    )


def log_local_bot_api_volume_status() -> None:
    status = inspect_local_bot_api_volume()
    if not status.configured:
        logger.info("Local Bot API volume: skipped (%s)", status.detail)
        return
    level = logging.INFO if status.ok else logging.ERROR
    logger.log(
        level,
        "Local Bot API volume: mounted=%s readable=%s path=%s — %s",
        status.mounted,
        status.readable,
        status.mount_path,
        status.detail,
    )
    if status.sample_entries:
        logger.log(level, "Local Bot API volume entries: %s", ", ".join(status.sample_entries))