from __future__ import annotations

from app.schemas.template import AudioSettings


def build_audio_filter(audio: AudioSettings, *, duration: float) -> str | None:
    if audio.mute_original:
        return None

    filters: list[str] = []
    if audio.original_volume != 1.0:
        filters.append(f"volume={audio.original_volume}")

    if audio.fade_in_seconds > 0:
        filters.append(f"afade=t=in:st=0:d={audio.fade_in_seconds}")
    if audio.fade_out_seconds > 0 and duration > audio.fade_out_seconds:
        start = max(0.0, duration - audio.fade_out_seconds)
        filters.append(f"afade=t=out:st={start}:d={audio.fade_out_seconds}")

    if not filters:
        return None
    return ",".join(filters)