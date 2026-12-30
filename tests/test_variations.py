from __future__ import annotations

from app.schemas.template import default_template_config
from app.services.variation_service import build_variant_configs


def test_build_five_variants_differ() -> None:
    base = default_template_config("Base")
    entries = build_variant_configs(base, 5)
    assert len(entries) == 5
    texts = {e.config.text.title.text for e in entries}
    volumes = {e.config.audio.original_volume for e in entries}
    assert len(texts) >= 2
    assert len(volumes) >= 2