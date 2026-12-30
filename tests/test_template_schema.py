from __future__ import annotations

import pytest

from app.schemas.template import TemplateConfig, default_template_config


def test_default_template_valid() -> None:
    cfg = default_template_config("Test")
    assert cfg.name == "Test"
    TemplateConfig.model_validate(cfg.model_dump())


def test_export_codec_validation() -> None:
    cfg = default_template_config()
    cfg.export.video_codec = "libx265"
    TemplateConfig.model_validate(cfg.model_dump())

    with pytest.raises(ValueError):
        TemplateConfig.model_validate(
            {**cfg.model_dump(), "export": {**cfg.export.model_dump(), "video_codec": "vp9"}}
        )