from __future__ import annotations

from app.core.config import Settings, get_settings


def test_settings_loads_from_env() -> None:
    settings = get_settings()
    assert settings.bot_token == "test-token"
    assert settings.app_env == "testing"
    assert settings.max_variants == 5
    assert settings.max_concurrent_renders == 1


def test_storage_paths_resolved_and_created() -> None:
    settings = get_settings()
    settings.ensure_storage_dirs()
    assert settings.input_dir.is_dir()
    assert settings.output_dir.is_dir()
    assert settings.temp_dir.is_dir()
    assert settings.storage_path.is_absolute()


def test_celery_urls_fallback_to_redis() -> None:
    settings = get_settings()
    assert settings.effective_celery_broker_url == settings.redis_url
    assert settings.effective_celery_result_backend == settings.redis_url


def test_empty_celery_optional_env_values_treated_as_none() -> None:
    settings = Settings.model_validate(
        {
            "BOT_TOKEN": "x",
            "TELEGRAM_ADMIN_IDS": "1",
            "DATABASE_URL": "postgresql+psycopg://u:p@localhost/db",
            "REDIS_URL": "redis://localhost/0",
            "CELERY_WORKER_CONCURRENCY": "",
            "CELERY_BROKER_URL": "",
        },
        by_name=True,
    )
    assert settings.celery_worker_concurrency is None
    assert settings.celery_broker_url is None
    assert settings.effective_worker_concurrency == 1


def test_max_video_size_bytes() -> None:
    settings = Settings.model_validate(
        {
            "BOT_TOKEN": "x",
            "TELEGRAM_ADMIN_IDS": "1",
            "DATABASE_URL": "postgresql+psycopg://u:p@localhost/db",
            "REDIS_URL": "redis://localhost/0",
            "MAX_VIDEO_SIZE_MB": 100,
        },
        by_name=True,
    )
    assert settings.max_video_size_bytes == 100 * 1024 * 1024


def test_effective_send_limit_with_local_bot_api() -> None:
    settings = Settings.model_validate(
        {
            "BOT_TOKEN": "x",
            "TELEGRAM_ADMIN_IDS": "1",
            "DATABASE_URL": "postgresql+psycopg://u:p@localhost/db",
            "REDIS_URL": "redis://localhost/0",
            "TELEGRAM_API_BASE_URL": "http://telegram-bot-api:8081",
            "TELEGRAM_MAX_SEND_MB": 49,
            "MAX_VIDEO_SIZE_MB": 500,
        },
        by_name=True,
    )
    assert settings.effective_telegram_max_send_mb == 200
    assert settings.effective_telegram_max_send_bytes >= 83 * 1024 * 1024


def test_effective_send_without_local_uses_cloud_limit() -> None:
    settings = Settings.model_validate(
        {
            "BOT_TOKEN": "x",
            "TELEGRAM_ADMIN_IDS": "1",
            "DATABASE_URL": "postgresql+psycopg://u:p@localhost/db",
            "REDIS_URL": "redis://localhost/0",
            "TELEGRAM_MAX_SEND_MB": 49,
        },
        by_name=True,
    )
    assert settings.effective_telegram_max_send_mb == 49