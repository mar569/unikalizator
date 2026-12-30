from __future__ import annotations

from app.core.config import Settings
from app.schemas.processing_profile import ProcessingProfile
from app.video_engine.encode_quality import _bump_x264_preset, resolve_uniqualize_encode


def _settings(**kwargs) -> Settings:
    base = {
        "BOT_TOKEN": "x",
        "DATABASE_URL": "postgresql+psycopg://u:p@localhost/db",
        "REDIS_URL": "redis://localhost/0",
        "UNIQUALIZE_CRF": 22,
        "UNIQUALIZE_FFMPEG_PRESET": "veryfast",
        "UNIQUALIZE_AUDIO_BITRATE_KBPS": 160,
    }
    base.update(kwargs)
    return Settings(**base)


def test_high_quality_mode_lowers_crf_and_bumps_preset() -> None:
    bal = resolve_uniqualize_encode(_settings(), ProcessingProfile.MEDIUM)
    high = resolve_uniqualize_encode(
        _settings(UNIQUALIZE_QUALITY_MODE="high"),
        ProcessingProfile.MEDIUM,
    )
    assert high[0] < bal[0]
    assert high[1] == _bump_x264_preset("veryfast", steps=1)
    assert high[2] is not None
    assert high[3] >= 192


def test_bump_preset_caps_at_slow() -> None:
    assert _bump_x264_preset("medium", steps=5) == "slow"