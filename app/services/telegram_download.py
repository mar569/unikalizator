from __future__ import annotations

import logging
from pathlib import Path

import httpx
from aiogram import Bot

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class TelegramDownloadError(RuntimeError):
    """Скачивание файла из Telegram не удалось."""


class LocalBotApiNotConfiguredError(TelegramDownloadError):
    """getFile вернул путь на диске API-сервера, но бот не настроен на Local Bot API."""


def is_local_bot_api_file_path(file_path: str | None) -> bool:
    """
    Облачный Bot API: относительные пути (`videos/file_1.mp4`).
    Local Bot API Server: абсолютные пути на хосте (`/var/lib/telegram-bot-api/...`).
    """
    if not file_path or not file_path.strip():
        return False
    normalized = file_path.replace("\\", "/")
    if normalized.startswith("/") and not normalized.startswith("//"):
        return True
    return Path(file_path).is_absolute()


def local_bot_api_download_urls(base_url: str, bot_token: str, file_path: str) -> list[str]:
    """
    Формат для self-hosted Bot API (см. core.telegram.org/bots/api#getfile).

    Для абсолютного file_path путь сразу после токена, без ``/file/bot<token>/`` + пути:
    верно ``{base}/file/bot{token}{file_path}`` (например ``…bot123:TOKEN/var/lib/…``).
    """
    base = base_url.rstrip("/")
    token = bot_token.strip()
    paths: list[str] = []
    if file_path.startswith("/"):
        paths.append(f"/file/bot{token}{file_path}")
    relative = file_path.lstrip("/")
    paths.append(f"/file/bot{token}/{relative}")

    seen: set[str] = set()
    urls: list[str] = []
    for path in paths:
        url = f"{base}{path}"
        if url not in seen:
            seen.add(url)
            urls.append(url)
    return urls


async def _stream_http_to_file(
    urls: list[str],
    destination: Path,
    *,
    timeout: float,
) -> None:
    last_error: Exception | None = None
    async with httpx.AsyncClient(timeout=timeout) as client:
        for url in urls:
            try:
                async with client.stream("GET", url) as response:
                    if response.status_code == 404:
                        last_error = httpx.HTTPStatusError(
                            "404",
                            request=response.request,
                            response=response,
                        )
                        continue
                    response.raise_for_status()
                    with destination.open("wb") as out:
                        async for chunk in response.aiter_bytes(chunk_size=1024 * 1024):
                            out.write(chunk)
                logger.info(
                    "Local Bot API HTTP download ok (%s)",
                    url.split("/file/bot", 1)[0],
                )
                return
            except httpx.HTTPError as exc:
                last_error = exc
                logger.warning(
                    "Local Bot API HTTP failed %s…: %s",
                    url[: min(96, len(url))],
                    exc,
                )
    destination.unlink(missing_ok=True)
    if last_error:
        raise TelegramDownloadError(
            f"Local Bot API: не удалось скачать файл по HTTP ({last_error})"
        ) from last_error
    raise TelegramDownloadError("Local Bot API: нет URL для скачивания")


async def download_via_local_bot_api(
    *,
    base_url: str,
    bot_token: str,
    file_path: str,
    destination: Path,
    timeout_seconds: float,
) -> None:
    """Единственный поддерживаемый способ чтения файлов с Local Bot API Server в Docker."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    urls = local_bot_api_download_urls(base_url, bot_token, file_path)
    await _stream_http_to_file(urls, destination, timeout=timeout_seconds)


async def download_telegram_file(bot: Bot, file_id: str, destination: Path) -> None:
    """
    Скачать файл Telegram в ``destination``.

    При ``TELEGRAM_API_BASE_URL`` всегда HTTP к local server (volume API не монтируем в бот —
    файлы принадлежат другому uid). ``bot.download()`` не используем: aiogram для абсолютных
    ``file_path`` открывает путь на диске → Permission denied.
    """
    settings = get_settings()
    destination.parent.mkdir(parents=True, exist_ok=True)

    tg_file = await bot.get_file(file_id)
    file_path = (tg_file.file_path or "").strip()

    if is_local_bot_api_file_path(file_path) and not settings.telegram_api_base_url:
        raise LocalBotApiNotConfiguredError(
            "Telegram вернул локальный путь к файлу, но TELEGRAM_API_BASE_URL не задан. "
            "Для файлов >20 MB нужен сервис telegram-bot-api в docker-compose.prod.yml."
        )

    if settings.telegram_api_base_url:
        if not file_path:
            raise TelegramDownloadError("getFile не вернул file_path (Local Bot API).")
        size_hint = tg_file.file_size or "?"
        logger.info(
            "Local Bot API download file_id=%s size=%s path=%s",
            file_id[:12],
            size_hint,
            file_path,
        )
        await download_via_local_bot_api(
            base_url=settings.telegram_api_base_url,
            bot_token=bot.token,
            file_path=file_path,
            destination=destination,
            timeout_seconds=float(settings.telegram_http_timeout_seconds),
        )
        return

    await bot.download(file_id, destination=destination)