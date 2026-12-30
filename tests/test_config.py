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