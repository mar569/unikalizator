#!/usr/bin/env python
"""Real FFmpeg audit for files in test_media/ (does not modify sources)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from app.schemas.template import default_template_config
from app.services.variation_service import build_variant_configs
from app.video_engine.pipeline import VideoPipeline
from app.video_engine.probe import probe_video


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def audit_file(source: Path, output_root: Path, *, trim_seconds: float | None) -> dict:
    probe = probe_video(source)
    job_dir = output_root / source.stem
    job_dir.mkdir(parents=True, exist_ok=True)

    base = default_template_config(source.stem)
    base.text.title.text = source.stem
    if trim_seconds:
        base.video.trim_end_seconds = trim_seconds

    variants = build_variant_configs(base, 5)
    pipeline = VideoPipeline()
    manifest, processing_report = pipeline.process_variants(
        job_id=0,
        source_path=source,
        output_dir=job_dir,
        variants=variants,
    )

    results = []
    for entry in manifest.variants:
        path = Path(entry.output_path) if entry.output_path else None
        row = {
            "variant": entry.variant_number,
            "label": entry.label,
            "status": entry.status,
            "error": entry.error,
        }
        if entry.analytics:
            row["filters"] = entry.analytics.video_filters
            row["render_sec"] = entry.analytics.render_time_seconds
            row["sha256_16"] = (entry.analytics.sha256 or "")[:16]
        if path and path.is_file():
            info = probe_video(path)
            row.update(
                {
                    "path": str(path),
                    "width": info.width,
                    "height": info.height,
                    "duration": round(info.duration, 2),
                    "has_audio": info.has_audio,
                    "size_bytes": path.stat().st_size,
                }
            )
        results.append(row)

    report = {
        "source": str(source),
        "probe": {
            "width": probe.width,
            "height": probe.height,
            "fps": probe.fps,
            "duration": probe.duration,
            "codec": probe.codec,
            "has_audio": probe.has_audio,
        },
        "output_dir": str(job_dir),
        "manifest": str(job_dir / "manifest.json"),
        "processing_report": str(job_dir / "processing_report.json"),
        "total_render_sec": processing_report.total_render_time_seconds,
        "variants": results,
    }
    (job_dir / "audit_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit test_media rendering")
    parser.add_argument(
        "--trim-seconds",
        type=float,
        default=None,
        help="Optional trim length for faster audit (full render if omitted)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("storage/output/audit_test_media"),
    )
    args = parser.parse_args()

    media_dir = _ROOT / "test_media"
    sources = sorted(media_dir.glob("*.mp4"))
    if not sources:
        print("No MP4 in test_media/")
        return 1

    failed = 0
    for source in sources:
        print(f"=== {source.name} ===")
        report = audit_file(source, args.output, trim_seconds=args.trim_seconds)
        print(json.dumps(report["probe"], ensure_ascii=False))
        for v in report["variants"]:
            mark = "OK" if v.get("status") == "ready" else "FAIL"
            print(f"  v{v['variant']}: {mark} {v.get('width')}x{v.get('height')} sha={v.get('sha256_16')}")
            if v.get("status") != "ready":
                failed += 1
                print("   ", v.get("error"))

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())