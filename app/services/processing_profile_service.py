from __future__ import annotations

from app.schemas.processing_profile import ProcessingProfile
from app.schemas.template import ColorPreset, TemplateConfig, default_template_config


def build_base_config(profile: ProcessingProfile, *, source_label: str = "") -> TemplateConfig:
    """Готовый MP4 из CapCut — дополнительная FFmpeg-обработка без перемонтажа."""
    cfg = default_template_config(name=source_label or profile.value)
    cfg.text.title.enabled = False
    cfg.text.subtitle.enabled = False
    cfg.video.aspect_ratio = cfg.video.aspect_ratio  # 9:16 default
    cfg.video.intro_enabled = False
    cfg.video.outro_enabled = False
    cfg.color.preset = ColorPreset.NONE
    cfg.export.width = 1080
    cfg.export.height = 1920
    cfg.export.match_source_fps = True
    cfg.export.crf = 18
    cfg.export.audio_bitrate_kbps = 256

    if profile == ProcessingProfile.UNIQUALIZE:
        cfg.color.brightness = 0.03
        cfg.color.contrast = 1.05
        cfg.color.saturation = 1.05
        cfg.export.preset = "veryfast"
        cfg.export.crf = 23
        cfg.export.audio_bitrate_kbps = 160
        return cfg

    if profile == ProcessingProfile.SOFT:
        cfg.color.brightness = 0.02
        cfg.color.contrast = 1.03
        cfg.color.saturation = 1.02
        cfg.color.gamma = 1.0
        cfg.color.sharpness = 0.15
        cfg.color.blur = 0.0
        cfg.audio.original_volume = 1.0
        return cfg

    if profile == ProcessingProfile.MEDIUM:
        cfg.color.brightness = 0.04
        cfg.color.contrast = 1.08
        cfg.color.saturation = 1.08
        cfg.color.gamma = 1.02
        cfg.color.hue = 3.0
        cfg.color.sharpness = 0.35
        cfg.color.blur = 0.0
        cfg.color.preset = ColorPreset.WARM
        cfg.color.preset_intensity = 0.35
        cfg.audio.original_volume = 0.98
        cfg.audio.fade_in_seconds = 0.15
        cfg.audio.fade_out_seconds = 0.2
        return cfg

    if profile == ProcessingProfile.STRONG:
        cfg.color.brightness = 0.06
        cfg.color.contrast = 1.14
        cfg.color.saturation = 1.15
        cfg.color.gamma = 1.05
        cfg.color.hue = 6.0
        cfg.color.sharpness = 0.55
        cfg.color.blur = 0.15
        cfg.color.preset = ColorPreset.CINEMATIC
        cfg.color.preset_intensity = 0.55
        cfg.video.scale = 1.03
        cfg.video.crop_x = 0.04
        cfg.audio.original_volume = 0.95
        cfg.audio.fade_in_seconds = 0.25
        cfg.audio.fade_out_seconds = 0.35
        cfg.video.intro_enabled = True
        cfg.video.intro_duration_seconds = 0.4
        return cfg

    raise ValueError(f"unknown profile: {profile}")