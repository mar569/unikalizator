from __future__ import annotations

from app.schemas.template import ColorPreset, ColorSettings


def build_color_filter(color: ColorSettings) -> str | None:
    parts: list[str] = []

    eq_parts: list[str] = []
    if color.brightness != 0.0:
        eq_parts.append(f"brightness={color.brightness}")
    if color.contrast != 1.0:
        eq_parts.append(f"contrast={color.contrast}")
    if color.saturation != 1.0:
        eq_parts.append(f"saturation={color.saturation}")
    if color.gamma != 1.0:
        eq_parts.append(f"gamma={color.gamma}")
    if eq_parts:
        parts.append("eq=" + ":".join(eq_parts))

    if color.hue != 0.0:
        parts.append(f"hue=h={color.hue}")

    if color.temperature != 0.0:
        temp = max(-1.0, min(1.0, color.temperature))
        rs = 0.02 * temp
        bs = -0.02 * temp
        parts.append(f"colorbalance=rs={rs}:gs=0:bs={bs}")

    if color.sharpness > 0:
        amount = min(2.0, color.sharpness)
        parts.append(f"unsharp=5:5:{amount}:5:5:0.0")

    if color.blur > 0:
        radius = min(10.0, color.blur)
        parts.append(f"boxblur=luma_radius={radius}:luma_power=1")

    preset_filter = _preset_filter(color)
    if preset_filter:
        parts.append(preset_filter)

    if not parts:
        return None
    return ",".join(parts)


def _preset_filter(color: ColorSettings) -> str | None:
    if color.preset == ColorPreset.NONE:
        return None
    intensity = color.preset_intensity
    if color.preset == ColorPreset.WARM:
        return f"colorbalance=rs={0.08 * intensity}:bs={-0.08 * intensity}"
    if color.preset == ColorPreset.COOL:
        return f"colorbalance=rs={-0.08 * intensity}:bs={0.08 * intensity}"
    if color.preset == ColorPreset.CINEMATIC:
        return (
            f"eq=contrast={1 + 0.12 * intensity}:saturation={1 - 0.15 * intensity},"
            f"colorbalance=rs={0.03 * intensity}:bs={-0.02 * intensity}"
        )
    if color.preset == ColorPreset.VIBRANT:
        return f"eq=saturation={1 + 0.35 * intensity}:contrast={1 + 0.08 * intensity}"
    return None