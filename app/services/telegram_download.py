from __future__ import annotations

import logging
import os
import shutil
from pathlib import Path

import httpx
from aiogram import Bot

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_LOCAL_API_FILES_ROOT = Path("/var/lib/telegram-bot-api")


def _path_under_local_api_storage(raw_path: str) -> bool:
    """Пути Local Bot API на volume — не читаем с диска (другой uid → errno 13)."""
    norm = raw_path.replace("\\", "/").lstrip("/")
    root = str(_LOCAL_API_FILES_ROOT).replace("\\", "/").lstrip("/")
    return norm == root or norm.startswith(f"{root}/") or raw_path.startswith(str(_LOCAL_API_FILES_ROOT))


def _local_api_download_urls(base: str, token: str, raw_path: str) -> list[str]:
    """Local Bot API: без лишнего '/' между token и абсолютным путём (иначе 404)."""
    base = base.rstrip("/")
    urls: list[str] = []
    if raw_path.startswith("/"):
        urls.append(f"{base}/file/bot{token}{raw_path}")
    stripped = raw_path.lstrip("/")
    urls.append(f"{base}/file/bot{token}/{stripped}")
    # dedupe preserving order
    seen: set[str] = set()
    out: list[str] = []
    for u in urls:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


async def _download_via_local_http(urls: list[str], destination: Path, timeout: float) -> None:
    last_error: Exception | None = None
    async with httpx.AsyncClient(timeout=timeout) as client:
        for url in urls:
            try:
                async with client.stream("GET", url) as response:
                    if response.status_code == 404:
                        last_error = httpx.HTTPStatusError(
                            "404", request=response.request, response=response
                        )
                        continue
                    response.raise_for_status()
                    with destination.open("wb") as out:
                        async for chunk in response.aiter_bytes(chunk_size=1024 * 1024):
                            out.write(chunk)
                logger.info("Local Bot API HTTP download ok: %s", url.split("/file/bot", 1)[0])
                return
            except httpx.HTTPError as exc:
                last_error = exc
                logger.warning("Local Bot API HTTP failed %s: %s", url[:80], exc)
    if last_error:
        raise last_error
    raise RuntimeError("no download URLs attempted")


async def download_telegram_file(bot: Bot, file_id: str, destination: Path) -> None:
    """
    Local Bot API: getFile.file_path — путь на сервере API.
    Копирование с volume часто даёт Permission denied (uid 101 vs app).
    Скачиваем по HTTP с корректным URL.
    """
    settings = get_settings()
    destination.parent.mkdir(parents=True, exist_ok=True)

    tg_file = await bot.get_file(file_id)
    raw_path = tg_file.file_path or ""
    if settings.telegram_api_base_url and raw_path:
        urls = _local_api_download_urls(
            settings.telegram_api_base_url,
            bot.token,
            raw_path,
        )
        if not _path_under_local_api_storage(raw_path):
            resolved = _resolve_local_api_path(raw_path)
            if resolved is not None and os.access(resolved, os.R_OK):
                try:
                    logger.info("Local Bot API file copy %s -> %s", resolved, destination)
                    shutil.copy2(resolved, destination)
                    return
                except OSError as exc:
                    logger.warning("local copy failed (%s), using HTTP", exc)
        else:
            logger.info("Local Bot API HTTP download (skip volume read): %s", raw_path)

        await _download_via_local_http(
            urls,
            destination,
            timeout=float(settings.telegram_http_timeout_seconds),
        )
        return

    await bot.download(file_id, destination=destination)


def _resolve_local_api_path(raw_path: str) -> Path | None:
    path = Path(raw_path)
    try:
        if path.is_file():
            return path
    except OSError:
        return None
    if not path.is_absolute():
        try:
            if not _LOCAL_API_FILES_ROOT.is_dir():
                return None
            nested = _LOCAL_API_FILES_ROOT / raw_path.lstrip("/")
            if nested.is_file():
                return nested
        except OSError:
            return None
    return None