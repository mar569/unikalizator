from __future__ import annotations

import json

from app.schemas.processing_profile import ProcessingProfile
from app.services.processing_profile_service import build_base_config
from app.services.variation_service import build_variants_for_profile


def _signature(cfg) -> str:
    payload = cfg.model_dump(mode="json")
    payload.pop("name", None)
    return json.dumps(payload, sort_keys=True)


def test_profiles_have_distinct_base_configs() -> None:
    sigs = {
        p: _signature(build_base_config(p))
        for p in ProcessingProfile
    }
    assert len(set(sigs.values())) == len(ProcessingProfile)


def test_profile_variants_match_requested_count() -> None:
    for profile in ProcessingProfile:
        for count in (1, 2, 5):
            entries = build_variants_for_profile(profile, count)
            assert len(entries) == count
            nums = {e.variant_number for e in entries}
            assert nums == set(range(1, count + 1))


def test_profile_variant_configs_differ() -> None:
    entries = build_variants_for_profile(ProcessingProfile.MEDIUM, 3)
    sigs = {_signature(e.config) for e in entries}
    assert len(sigs) == 3