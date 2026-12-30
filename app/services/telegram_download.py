from __future__ import annotations

import logging
import shutil
from pathlib import Path

from aiogram import Bot

from app.core.config import get_settings
from app.services.local_bot_api_volume import local_api_files_root

logger = logging.getLogger(__name__)


class TelegramDownloadError(RuntimeError):
    """Скачивание файла из Telegram не удалось."""


class LocalBotApiNotConfiguredError(TelegramDownloadError):
    """getFile вернул путь на диске API-сервера, но volume не доступен боту."""


def is_local_bot_api_file_path(file_path: str | None) -> bool:
    """
    Облачный Bot API: относительные пути (`videos/file_1.mp4`).
    Local Bot API (TELEGRAM_LOCAL=1): абсолютные пути на volume (`/var/lib/telegram-bot-api/...`).

    В local mode HTTP ``/file/bot<token>/...`` на API-сервере **не отдаёт** файлы (404) —
    их нужно читать с диска (см. tdlib/telegram-bot-api, ответы maintainers).
    """
    if not file_path or not file_path.strip():
        return False
    normalized = file_path.replace("\\", "/")
    if normalized.startswith("/") and not normalized.startswith("//"):
        return True
    return Path(file_path).is_absolute()


def resolve_local_bot_api_path(file_path: str) -> Path:
    """Путь к файлу на общем volume (тот же путь, что вернул getFile)."""
    raw = file_path.strip()
    path = Path(raw)
    candidates: list[Path] = [path]
    if not path.is_absolute():
        candidates.append(local_api_files_root() / raw.lstrip("/"))

    last_os_error: OSError | None = None
    for candidate in candidates:
        try:
            if candidate.is_file():
                return candidate
        except OSError as exc:
            last_os_error = exc
            continue

    if last_os_error is not None:
        raise TelegramDownloadError(
            f"Нет доступа к файлу Local Bot API ({last_os_error}). "
            "На VPS: общий volume и uid 1000 у telegram-bot-api (scripts/telegram-bot-api-entrypoint.sh)."
        ) from last_os_error

    raise TelegramDownloadError(
        f"Файл Local Bot API не найден на volume: {raw}. "
        "Проверьте, что контейнер bot монтирует telegram_bot_api_data в /var/lib/telegram-bot-api."
    )


def copy_local_bot_api_file(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        shutil.copy2(source, destination)
    except OSError as exc:
        raise TelegramDownloadError(
            f"Не удалось скопировать файл с Local Bot API volume ({exc}). "
            "Пересоберите stack: telegram-bot-api с scripts/telegram-bot-api-entrypoint.sh "
            "(uid 1000), bot с read-only volume."
        ) from exc


async def download_telegram_file(bot: Bot, file_id: str, destination: Path) -> None:
    """
    Скачать файл в ``destination``.

  * **TELEGRAM_LOCAL:** getFile → абсолютный путь; копирование с общего volume (не HTTP).
  * **Облачный API:** ``bot.download()`` по относительному file_path.
    """
    settings = get_settings()
    destination.parent.mkdir(parents=True, exist_ok=True)

    tg_file = await bot.get_file(file_id)
    file_path = (tg_file.file_path or "").strip()

    if is_local_bot_api_file_path(file_path):
        if not settings.uses_local_telegram_api:
            raise LocalBotApiNotConfiguredError(
                "Telegram вернул локальный путь к файлу — нужен Local Bot API и общий volume в compose."
            )
        source = resolve_local_bot_api_path(file_path)
        logger.info(
            "Local Bot API volume copy %s -> %s (size=%s)",
            source,
            destination,
            tg_file.file_size or "?",
        )
        copy_local_bot_api_file(source, destination)
        return

    if settings.uses_local_telegram_api and file_path:
        source = resolve_local_bot_api_path(file_path)
        copy_local_bot_api_file(source, destination)
        return

    await bot.download(file_id, destination=destination)