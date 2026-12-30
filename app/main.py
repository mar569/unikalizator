from __future__ import annotations

import argparse
import logging
import subprocess
import sys

from app.core.config import get_settings
from app.core.ffmpeg import verify_binary_available, verify_ffprobe_available
from app.core.logging import setup_logging
from app.core.security import parse_admin_ids

logger = logging.getLogger(__name__)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reels-unique-studio",
        description="Reels Unique Studio",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="Проверить конфигурацию и зависимости")
    check.add_argument(
        "--skip-ffmpeg",
        action="store_true",
        help="Не проверять наличие ffmpeg/ffprobe в PATH",
    )
    check.add_argument(
        "--skip-db",
        action="store_true",
        help="Не проверять подключение к PostgreSQL",
    )

    sub.add_parser("bot", help="Запуск Telegram-бота (polling)")
    sub.add_parser("telegram-diag", help="Проверка BOT_TOKEN и Telegram API (getMe, webhook)")
    return parser


def run_check(*, skip_ffmpeg: bool, skip_db: bool) -> int:
    settings = get_settings()
    settings.ensure_storage_dirs()

    admins = parse_admin_ids(settings.telegram_admin_ids)
    if not settings.bot_token.strip():
        logger.error("BOT_TOKEN не задан")
        return 1
    if not admins:
        logger.error("TELEGRAM_ADMIN_IDS пуст — укажите хотя бы один ID")
        return 1
    if not settings.database_url.strip():
        logger.error("DATABASE_URL не задан")
        return 1
    if not settings.redis_url.strip():
        logger.error("REDIS_URL не задан")
        return 1

    for path, label in (
        (settings.input_dir, "input"),
        (settings.output_dir, "output"),
        (settings.temp_dir, "temp"),
    ):
        if not path.is_dir():
            logger.error("Каталог storage/%s недоступен: %s", label, path)
            return 1

    logger.info("APP_ENV=%s", settings.app_env)
    logger.info("Storage: %s", settings.storage_path)
    logger.info("Admins: %d ID(s)", len(admins))

    if not skip_db:
        try:
            from sqlalchemy import text

            from app.database.session import get_engine

            with get_engine().connect() as conn:
                conn.execute(text("SELECT 1"))
            logger.info("PostgreSQL доступен")
        except Exception as exc:
            logger.error("PostgreSQL недоступен: %s", exc)
            return 1

    if skip_ffmpeg:
        logger.info("Проверка FFmpeg пропущена (--skip-ffmpeg)")
        return 0

    try:
        ffmpeg = verify_binary_available()
        if ffmpeg.returncode != 0:
            logger.error("ffmpeg завершился с кодом %s", ffmpeg.returncode)
            return 1
        ffprobe = verify_ffprobe_available()
        if ffprobe.returncode != 0:
            logger.error("ffprobe завершился с кодом %s", ffprobe.returncode)
            return 1
    except (OSError, subprocess.TimeoutExpired) as exc:
        logger.error("FFmpeg/FFprobe недоступны: %s", exc)
        return 1

    logger.info("ffmpeg и ffprobe доступны")
    return 0


def run_telegram_diag() -> int:
    import asyncio

    from app.bot.factory import create_bot
    from app.core.security import parse_admin_ids
    from app.services.local_bot_api_volume import inspect_local_bot_api_volume

    settings = get_settings()
    admins = parse_admin_ids(settings.telegram_admin_ids)
    volume = inspect_local_bot_api_volume()
    if volume.configured:
        logger.info(
            "Local Bot API volume: ok=%s path=%s — %s",
            volume.ok,
            volume.mount_path,
            volume.detail,
        )
        if volume.sample_entries:
            logger.info("volume top-level: %s", ", ".join(volume.sample_entries))
        if not volume.ok:
            return 1

    async def _run() -> int:
        bot = create_bot()
        try:
            me = await bot.get_me()
            logger.info("getMe: @%s id=%s", me.username, me.id)
            info = await bot.get_webhook_info()
            logger.info("webhook url=%s pending=%s", info.url or "(none)", info.pending_update_count)
            if settings.telegram_api_base_url:
                logger.info("TELEGRAM_API_BASE_URL=%s", settings.telegram_api_base_url)
            logger.info("TELEGRAM_ADMIN_IDS count=%s", len(admins))
            return 0
        except Exception as exc:
            logger.error("Telegram API error: %s", exc)
            return 1
        finally:
            await bot.session.close()

    return asyncio.run(_run())


def run_bot() -> int:
    from app.bot.runner import run_polling_entrypoint

    try:
        run_polling_entrypoint()
    except SystemExit as exc:
        code = exc.code
        return int(code) if isinstance(code, int) else 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    get_settings.cache_clear()
    setup_logging(get_settings().log_level)

    if args.command == "check":
        return run_check(skip_ffmpeg=args.skip_ffmpeg, skip_db=args.skip_db)
    if args.command == "telegram-diag":
        return run_telegram_diag()
    if args.command == "bot":
        try:
            return run_bot()
        except KeyboardInterrupt:
            return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())