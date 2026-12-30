from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from aiogram import Bot
from aiogram.exceptions import TelegramNetworkError, TelegramServerError
from aiogram.types import FSInputFile

from app.bot.factory import create_bot
from app.core.config import get_settings
from app.database.models import JobStatusEnum, ProcessingJob

logger = logging.getLogger(__name__)


async def _send_with_retry(coro_factory, *, label: str) -> bool:
    settings = get_settings()
    for attempt in range(1, settings.telegram_delivery_retries + 1):
        try:
            await coro_factory()
            return True
        except (TelegramNetworkError, TelegramServerError) as exc:
            delay = min(30, 2**attempt)
            logger.warning("%s failed (attempt %s): %s", label, attempt, exc)
            await asyncio.sleep(delay)
        except Exception:
            logger.exception("%s failed permanently", label)
            return False
    return False


async def _notify_async(telegram_id: int, job: ProcessingJob) -> None:
    settings = get_settings()
    bot = create_bot()
    try:
        if job.status == JobStatusEnum.FAILED:
            await _send_with_retry(
                lambda: bot.send_message(
                    telegram_id,
                    f"❌ Обработка #{job.id} не удалась.\n{job.error_message or 'Ошибка без описания'}",
                ),
                label="status message",
            )
            return

        if job.status == JobStatusEnum.CANCELLED:
            await _send_with_retry(
                lambda: bot.send_message(telegram_id, f"⏹ Задача #{job.id} отменена."),
                label="cancel message",
            )
            return

        header = f"✅ Задача #{job.id}: "
        if job.status == JobStatusEnum.PARTIALLY_COMPLETED:
            header = f"⚠️ Задача #{job.id} (частично): "
        await _send_with_retry(
            lambda: bot.send_message(telegram_id, header + job.status.value),
            label="complete message",
        )

        for output in sorted(job.outputs, key=lambda o: o.variant_number):
            if output.status.value != "READY" or not output.file_path:
                await _send_with_retry(
                    lambda o=output: bot.send_message(
                        telegram_id,
                        f"Вариант {o.variant_number}: не создан. {o.error_message or ''}",
                    ),
                    label=f"variant {output.variant_number} error",
                )
                continue
            path = Path(output.file_path)
            if not path.is_file():
                continue
            size = path.stat().st_size
            if size > settings.telegram_max_send_bytes:
                await _send_with_retry(
                    lambda o=output, sz=size: bot.send_message(
                        telegram_id,
                        f"Вариант {o.variant_number}: файл {sz // (1024 * 1024)} MB — "
                        f"слишком большой для стандартного Bot API (лимит {settings.telegram_max_send_mb} MB). "
                        "Файл сохранён на сервере в storage/output. "
                        "Для больших файлов подключите Local Telegram Bot API Server "
                        "(TELEGRAM_API_BASE_URL).",
                    ),
                    label=f"variant {output.variant_number} too large",
                )
                continue

            file_input = FSInputFile(path)

            async def _send_video(fi=file_input, num=output.variant_number) -> None:
                await bot.send_video(
                    telegram_id,
                    fi,
                    caption=f"Вариант {num}",
                )

            await _send_with_retry(_send_video, label=f"variant {output.variant_number} video")
    finally:
        await bot.session.close()


def notify_job_completed(telegram_id: int, job: ProcessingJob) -> None:
    try:
        asyncio.run(_notify_async(telegram_id, job))
    except Exception:
        logger.exception("failed to notify user %s about job %s", telegram_id, job.id)


async def _send_output_file(bot: Bot, telegram_id: int, path: Path, variant_number: int) -> bool:
    settings = get_settings()
    if not path.is_file():
        return False
    size = path.stat().st_size
    if size > settings.telegram_max_send_bytes:
        await _send_with_retry(
            lambda: bot.send_message(
                telegram_id,
                f"Вариант {variant_number}: файл слишком большой для Bot API "
                f"(>{settings.telegram_max_send_mb} MB). Файл на сервере: {path}",
            ),
            label="resend too large",
        )
        return False
    file_input = FSInputFile(path)
    return await _send_with_retry(
        lambda: bot.send_video(
            telegram_id,
            file_input,
            caption=f"Вариант {variant_number} (повторная отправка)",
        ),
        label=f"resend variant {variant_number}",
    )


def resend_variant(telegram_id: int, file_path: str, variant_number: int) -> bool:
    """Отправить готовый MP4 без повторного рендеринга."""
    path = Path(file_path)

    async def _run() -> bool:
        bot = create_bot()
        try:
            return await _send_output_file(bot, telegram_id, path, variant_number)
        finally:
            await bot.session.close()

    try:
        return asyncio.run(_run())
    except Exception:
        logger.exception("resend variant %s failed for user %s", variant_number, telegram_id)
        return False