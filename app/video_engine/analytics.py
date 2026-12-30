from __future__ import annotations

import hashlib
from pathlib import Path

from app.schemas.render_report import VideoProbeSummary
from app.video_engine.probe import probe_video


def probe_summary(path: Path) -> VideoProbeSummary:
    info = probe_video(path)
    return VideoProbeSummary(
        width=info.width,
        height=info.height,
        fps=info.fps,
        duration=info.duration,
        codec=info.codec,
        has_audio=info.has_audio,
    )


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()