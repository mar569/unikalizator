from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    bot_token: str = Field(alias="BOT_TOKEN")
    telegram_admin_ids: str = Field(default="", alias="TELEGRAM_ADMIN_IDS")

    database_url: str = Field(alias="DATABASE_URL")
    redis_url: str = Field(alias="REDIS_URL")

    app_env: Literal["development", "production", "testing"] = Field(
        default="development",
        alias="APP_ENV",
    )
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO",
        alias="LOG_LEVEL",
    )
    storage_path: Path = Field(default=Path("storage"), alias="STORAGE_PATH")

    max_video_size_mb: int = Field(default=500, ge=1, le=2000, alias="MAX_VIDEO_SIZE_MB")
    max_video_duration_seconds: int = Field(
        default=120,
        ge=1,
        alias="MAX_VIDEO_DURATION_SECONDS",
    )

    default_output_width: int = Field(default=1080, ge=1, alias="DEFAULT_OUTPUT_WIDTH")
    default_output_height: int = Field(default=1920, ge=1, alias="DEFAULT_OUTPUT_HEIGHT")
    default_output_fps: int = Field(default=30, ge=1, alias="DEFAULT_OUTPUT_FPS")

    max_variants: int = Field(default=5, ge=1, le=5, alias="MAX_VARIANTS")
    default_variants_count: int = Field(default=1, ge=1, le=5, alias="DEFAULT_VARIANTS_COUNT")
    uniqualize_quality_mode: Literal["balanced", "high"] = Field(
        default="balanced",
        alias="UNIQUALIZE_QUALITY_MODE",
        description="high — ниже CRF, медленнее preset, лучше детализация (дольше на VPS)",
    )
    uniqualize_ffmpeg_preset: str = Field(
        default="veryfast",
        alias="UNIQUALIZE_FFMPEG_PRESET",
        description="x264 preset для быстрой уникализации",
    )
    uniqualize_match_source_resolution: bool = Field(
        default=True,
        alias="UNIQUALIZE_MATCH_SOURCE_RESOLUTION",
        description="Не уменьшать ниже исходного display-разрешения, если влезает в max",
    )
    uniqualize_max_output_width: int = Field(
        default=1440,
        ge=320,
        le=3840,
        alias="UNIQUALIZE_MAX_OUTPUT_WIDTH",
    )
    uniqualize_max_output_height: int = Field(
        default=2560,
        ge=320,
        le=3840,
        alias="UNIQUALIZE_MAX_OUTPUT_HEIGHT",
    )
    uniqualize_crf: int = Field(default=22, ge=18, le=30, alias="UNIQUALIZE_CRF")
    uniqualize_audio_bitrate_kbps: int = Field(
        default=160,
        ge=96,
        le=320,
        alias="UNIQUALIZE_AUDIO_BITRATE_KBPS",
    )
    max_concurrent_renders: int = Field(default=1, ge=1, alias="MAX_CONCURRENT_RENDERS")

    ffmpeg_bin: str = Field(default="ffmpeg", alias="FFMPEG_BIN")
    ffprobe_bin: str = Field(default="ffprobe", alias="FFPROBE_BIN")
    ffmpeg_render_timeout_seconds: int = Field(
        default=7200,
        ge=60,
        alias="FFMPEG_RENDER_TIMEOUT_SECONDS",
    )

    celery_broker_url: str | None = Field(default=None, alias="CELERY_BROKER_URL")
    celery_result_backend: str | None = Field(default=None, alias="CELERY_RESULT_BACKEND")
    celery_worker_concurrency: int | None = Field(default=None, ge=1, alias="CELERY_WORKER_CONCURRENCY")
    celery_task_max_retries: int = Field(default=1, ge=0, le=5, alias="CELERY_TASK_MAX_RETRIES")

    telegram_max_send_mb: int = Field(
        default=49,
        ge=1,
        le=2000,
        alias="TELEGRAM_MAX_SEND_MB",
    )
    telegram_bot_download_max_mb: int = Field(
        default=20,
        ge=1,
        le=2000,
        alias="TELEGRAM_BOT_DOWNLOAD_MAX_MB",
        description="Лимит Bot API на скачивание без Local Bot API Server",
    )
    telegram_api_base_url: str | None = Field(default=None, alias="TELEGRAM_API_BASE_URL")
    telegram_local_files_root: str | None = Field(
        default=None,
        alias="TELEGRAM_LOCAL_FILES_ROOT",
        description="Корень volume Local Bot API в контейнере бота (по умолчанию /var/lib/telegram-bot-api)",
    )
    telegram_http_timeout_seconds: int = Field(
        default=7200,
        ge=60,
        alias="TELEGRAM_HTTP_TIMEOUT_SECONDS",
    )
    telegram_delivery_retries: int = Field(default=3, ge=1, le=10, alias="TELEGRAM_DELIVERY_RETRIES")

    bot_polling_enabled: bool = Field(default=True, alias="BOT_POLLING_ENABLED")
    bot_polling_lock_key: str = Field(default="reels:bot:polling_lock", alias="BOT_POLLING_LOCK_KEY")
    bot_polling_lock_ttl_seconds: int = Field(default=45, ge=10, alias="BOT_POLLING_LOCK_TTL_SECONDS")

    storage_temp_max_age_hours: int = Field(default=48, ge=1, alias="STORAGE_TEMP_MAX_AGE_HOURS")
    storage_min_free_gb: float = Field(default=2.0, ge=0.5, alias="STORAGE_MIN_FREE_GB")

    postgres_password: str | None = Field(default=None, alias="POSTGRES_PASSWORD")

    @field_validator(
        "celery_broker_url",
        "celery_result_backend",
        "celery_worker_concurrency",
        "telegram_api_base_url",
        "telegram_local_files_root",
        "postgres_password",
        mode="before",
    )
    @classmethod
    def _empty_optional_to_none(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("storage_path", mode="before")
    @classmethod
    def _resolve_storage_path(cls, value: str | Path) -> Path:
        path = Path(value)
        if not path.is_absolute():
            path = _PROJECT_ROOT / path
        return path

    @field_validator("bot_token")
    @classmethod
    def _strip_token(cls, value: str) -> str:
        return value.strip()

    @property
    def project_root(self) -> Path:
        return _PROJECT_ROOT

    @property
    def input_dir(self) -> Path:
        return self.storage_path / "input"

    @property
    def output_dir(self) -> Path:
        return self.storage_path / "output"

    @property
    def temp_dir(self) -> Path:
        return self.storage_path / "temp"

    @property
    def subs_dir(self) -> Path:
        return self.storage_path / "subs"

    @property
    def max_video_size_bytes(self) -> int:
        return self.max_video_size_mb * 1024 * 1024

    @property
    def telegram_max_send_bytes(self) -> int:
        return self.telegram_max_send_mb * 1024 * 1024

    @property
    def effective_telegram_max_send_mb(self) -> int:
        """Лимит отправки MP4 в чат. Local Bot API — не 49 MB облака."""
        if not self.uses_local_telegram_api:
            return self.telegram_max_send_mb
        configured = self.telegram_max_send_mb
        if configured <= 49:
            configured = 200
        return min(self.max_video_size_mb, configured)

    @property
    def effective_telegram_max_send_bytes(self) -> int:
        return self.effective_telegram_max_send_mb * 1024 * 1024

    @property
    def telegram_bot_download_max_bytes(self) -> int:
        return self.telegram_bot_download_max_mb * 1024 * 1024

    @property
    def effective_bot_download_max_bytes(self) -> int:
        """Сколько бот реально может скачать через Telegram."""
        if self.uses_local_telegram_api:
            return self.max_video_size_bytes
        return min(self.max_video_size_bytes, self.telegram_bot_download_max_bytes)

    @property
    def uses_local_telegram_api(self) -> bool:
        """Self-hosted Bot API Server (большие файлы, HTTP-с download)."""
        return bool(self.telegram_api_base_url)

    @property
    def effective_celery_broker_url(self) -> str:
        return self.celery_broker_url or self.redis_url

    @property
    def effective_celery_result_backend(self) -> str:
        return self.celery_result_backend or self.redis_url

    @property
    def effective_worker_concurrency(self) -> int:
        return self.celery_worker_concurrency or self.max_concurrent_renders

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    def ensure_storage_dirs(self) -> None:
        for directory in (
            self.input_dir,
            self.output_dir,
            self.temp_dir,
            self.subs_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)

    def redacted_summary(self) -> dict[str, str | int | bool]:
        """Safe values for logs (no secrets)."""
        return {
            "app_env": self.app_env,
            "log_level": self.log_level,
            "storage_path": str(self.storage_path),
            "max_concurrent_renders": self.max_concurrent_renders,
            "telegram_max_send_mb": self.telegram_max_send_mb,
            "effective_telegram_max_send_mb": self.effective_telegram_max_send_mb,
            "uses_local_telegram_api": self.uses_local_telegram_api,
            "bot_polling_enabled": self.bot_polling_enabled,
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()