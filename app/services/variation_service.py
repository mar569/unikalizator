from __future__ import annotations

import json
from copy import deepcopy

from app.schemas.processing import VariantManifestEntry
from app.schemas.processing_profile import ProcessingProfile
from app.schemas.template import ColorPreset, TemplateConfig, TextPosition

_EDITORIAL_LABELS = (
    "Основная композиция",
    "Альтернативный заголовок",
    "Другое кадрирование и цвет",
    "Графика и вступление",
    "Альтернативный текст",
)

_PROFILE_LABELS = (
    "Вариант 1",
    "Вариант 2",
    "Вариант 3",
    "Вариант 4",
    "Вариант 5",
)


def build_variant_configs(
    base: TemplateConfig,
    count: int,
    *,
    profile: ProcessingProfile | None = None,
) -> list[VariantManifestEntry]:
    if count < 1 or count > 5:
        raise ValueError("variants must be between 1 and 5")

    labels = _PROFILE_LABELS if profile is not None else _EDITORIAL_LABELS
    entries: list[VariantManifestEntry] = []
    signatures: set[str] = set()

    for index in range(count):
        number = index + 1
        cfg = deepcopy(base)
        cfg.name = f"{base.name} — вариант {number}"
        if profile is not None:
            _apply_profile_variant_diff(cfg, number, profile)
        else:
            _apply_editorial_diff(cfg, number)
        signature = _config_signature(cfg)
        if signature in signatures:
            cfg.color.brightness = round(cfg.color.brightness + 0.03 * number, 3)
            cfg.video.crop_x = round(cfg.video.crop_x + 0.02 * number, 3)
            signature = _config_signature(cfg)
        signatures.add(signature)

        entries.append(
            VariantManifestEntry(
                variant_number=number,
                label=labels[index],
                config=cfg,
            )
        )
    return entries


def build_variants_for_profile(
    profile: ProcessingProfile,
    count: int,
    *,
    source_label: str = "",
    job_id: int = 0,
) -> list[VariantManifestEntry]:
    """Варианты с детерминированной уникализацией (seed = job_id + номер варианта)."""
    from app.video_engine.uniqualize import derive_uniqualize_knobs, knobs_to_template_config

    base_name = source_label or profile.value
    entries: list[VariantManifestEntry] = []
    for index in range(count):
        number = index + 1
        seed = job_id * 10_000 + number if job_id else number * 9973
        knobs = derive_uniqualize_knobs(
            seed,
            profile=profile,
            variant_index=number,
        )
        label = f"Уникальный {number}" if profile == ProcessingProfile.UNIQUALIZE else f"Вариант {number}"
        cfg = knobs_to_template_config(knobs, label=f"{base_name} — {label}")
        entries.append(
            VariantManifestEntry(
                variant_number=number,
                label=label,
                config=cfg,
            )
        )
    return entries


def _config_signature(cfg: TemplateConfig) -> str:
    payload = cfg.model_dump(mode="json")
    payload.pop("name", None)
    return json.dumps(payload, sort_keys=True, ensure_ascii=False)


def _apply_editorial_diff(cfg: TemplateConfig, variant: int) -> None:
    if variant == 1:
        return
    if variant == 2:
        cfg.text.title.enabled = True
        cfg.text.title.text = f"{cfg.text.title.text or cfg.name} — редакция B"
        cfg.text.title.position = TextPosition.TOP
        cfg.text.subtitle.enabled = True
        cfg.text.subtitle.text = "Вариант с акцентом на заголовок"
        cfg.text.subtitle.position = TextPosition.CENTER
        cfg.audio.fade_in_seconds = 0.3
        return
    if variant == 3:
        cfg.video.crop_x = 0.12
        cfg.video.scale = 1.08
        cfg.color.preset = ColorPreset.CINEMATIC
        cfg.color.preset_intensity = 0.65
        cfg.color.saturation = 1.12
        cfg.color.contrast = 1.08
        cfg.color.hue = 8.0
        cfg.color.gamma = 1.05
        return
    if variant == 4:
        cfg.video.intro_enabled = True
        cfg.video.intro_duration_seconds = 1.2
        cfg.video.outro_enabled = True
        cfg.video.outro_duration_seconds = 0.8
        cfg.graphics.frame_enabled = True
        cfg.graphics.frame_width = 8
        cfg.graphics.logo.enabled = bool(cfg.graphics.logo.asset_path)
        cfg.graphics.watermark.enabled = bool(cfg.graphics.watermark.asset_path)
        cfg.graphics.watermark.opacity = 0.35
        cfg.color.sharpness = 0.4
        return
    if variant == 5:
        cfg.video.crop_y = -0.15
        cfg.video.scale = 1.12
        cfg.video.playback_speed = 1.03
        cfg.text.title.position = TextPosition.BOTTOM
        cfg.text.title.enabled = True
        cfg.text.title.text = (cfg.text.title.text or cfg.name)[:40]
        cfg.text.subtitle.enabled = True
        cfg.text.subtitle.text = "Вертикаль 9:16 — нижняя подача"
        cfg.audio.original_volume = 0.85
        cfg.audio.fade_out_seconds = 1.5
        cfg.color.preset = ColorPreset.VIBRANT
        cfg.color.preset_intensity = 0.5
        cfg.color.brightness = 0.05
        cfg.color.blur = 0.35
        return


def _apply_profile_variant_diff(
    cfg: TemplateConfig,
    variant: int,
    profile: ProcessingProfile,
) -> None:
    if variant == 1:
        return

    intensity = 1.0
    if profile == ProcessingProfile.SOFT:
        intensity = 0.35
    elif profile == ProcessingProfile.MEDIUM:
        intensity = 0.65

    if variant == 2:
        cfg.video.crop_x = round(cfg.video.crop_x + 0.05 * intensity, 3)
        cfg.color.contrast = round(cfg.color.contrast + 0.03 * intensity, 3)
        return
    if variant == 3:
        cfg.video.crop_y = round(cfg.video.crop_y - 0.06 * intensity, 3)
        cfg.color.saturation = round(cfg.color.saturation + 0.05 * intensity, 3)
        cfg.color.hue = round(cfg.color.hue + 4.0 * intensity, 1)
        return
    if variant == 4:
        cfg.color.sharpness = round(cfg.color.sharpness + 0.2 * intensity, 2)
        if intensity > 0.5:
            cfg.graphics.frame_enabled = True
            cfg.graphics.frame_width = 4
        cfg.audio.fade_out_seconds = max(cfg.audio.fade_out_seconds, 0.4 * intensity)
        return
    if variant == 5:
        cfg.video.scale = round(cfg.video.scale + 0.04 * intensity, 3)
        if intensity > 0.4:
            cfg.color.preset = ColorPreset.VIBRANT
            cfg.color.preset_intensity = round(0.25 + 0.25 * intensity, 2)
        cfg.color.blur = round(cfg.color.blur + 0.12 * intensity, 2)
        cfg.video.playback_speed = round(cfg.video.playback_speed + 0.02 * intensity, 3)
        return