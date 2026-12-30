from __future__ import annotations

from app.schemas.template import default_template_config
from app.services.variation_service import build_variant_configs


def test_five_variants_have_distinct_configs() -> None:
    entries = build_variant_configs(default_template_config("X"), 5)
    sigs = [e.config.model_dump_json() for e in entries]
    assert len(set(sigs)) == 5