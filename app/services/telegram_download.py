from __future__ import annotations

import logging
import shutil
from pathlib import Path

from aiogram import Bot

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_LOCAL_API_FILES_ROOT = Path("/var/lib/telegram-bot-api")


async def download_telegram_file(bot: Bot, file_id: str, destination: Path) -> None:
    """
    С Local Bot API getFile.file_path — абсолютный путь на volume telegram-bot-api.
    Копируем с диска (общий mount), иначе aiogram даёт 404 на /file/bot...//var/...
    """
    settings = get_settings()
    destination.parent.mkdir(parents=True, exist_ok=True)

    tg_file = await bot.get_file(file_id)
    raw_path = tg_file.file_path
    if settings.telegram_api_base_url and raw_path:
        resolved = _resolve_local_api_path(raw_path)
        if resolved is not None:
            logger.info("Local Bot API file copy %s -> %s", resolved, destination)
            shutil.copy2(resolved, destination)
            return

    await bot.download(file_id, destination=destination)


def _resolve_local_api_path(raw_path: str) -> Path | None:
    path = Path(raw_path)
    if path.is_file():
        return path
    if not path.is_absolute() and _LOCAL_API_FILES_ROOT.is_dir():
        nested = _LOCAL_API_FILES_ROOT / raw_path.lstrip("/")
        if nested.is_file():
            return nested
    return None