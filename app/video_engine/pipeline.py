from __future__ import annotations

import json
import logging
import time
from pathlib import Path

from app.schemas.processing import JobManifest, VariantManifestEntry
from app.schemas.processing_profile import ProcessingProfile
from app.schemas.render_report import ProcessingReport, VariantRenderReport
from app.video_engine.exporter import render_variant
from app.video_engine.uniqualize import (
    derive_uniqualize_knobs,
    render_uniqualize_variant,
    uses_fast_uniqualize_path,
)

logger = logging.getLogger(__name__)


class VideoPipeline:
    def process_variants(
        self,
        *,
        job_id: int,
        source_path: Path,
        output_dir: Path,
        variants: list[VariantManifestEntry],
        progress_callback=None,
        template_name: str | None = None,
        processing_profile: ProcessingProfile | None = None,
    ) -> tuple[JobManifest, ProcessingReport]:
        output_dir.mkdir(parents=True, exist_ok=True)
        manifest = JobManifest(
            job_id=job_id,
            source_file=str(source_path),
            template_name=template_name,
            variants=variants,
        )
        report = ProcessingReport(
            job_id=job_id,
            source_file=str(source_path),
            template_name=template_name,
        )
        total = len(variants)
        job_t0 = time.perf_counter()

        for index, entry in enumerate(variants):
            out_path = output_dir / f"job{job_id}_variant{entry.variant_number}.mp4"
            logger.info(
                "job %s variant %s/%s rendering to %s",
                job_id,
                entry.variant_number,
                total,
                out_path.name,
            )
            if progress_callback:
                # Пока FFmpeg кодирует один вариант, в БД иначе долго остаётся 0%.
                started_pct = max(1.0, (index / total) * 100.0)
                progress_callback(started_pct)
            try:
                if processing_profile and uses_fast_uniqualize_path(processing_profile):
                    seed = job_id * 10_000 + entry.variant_number
                    knobs = derive_uniqualize_knobs(
                        seed,
                        profile=processing_profile,
                        variant_index=entry.variant_number,
                    )
                    encode_cb = None
                    if progress_callback:
                        span_start = max(1.0, (index / total) * 100.0)
                        span_end = ((index + 1) / total) * 100.0

                        def encode_cb(ratio: float, _s=span_start, _e=span_end) -> None:
                            progress_callback(_s + ratio * (_e - _s))

                    _, variant_report = render_uniqualize_variant(
                        source_path,
                        out_path,
                        entry.config,
                        knobs,
                        variant_number=entry.variant_number,
                        label=entry.label,
                        encode_progress=encode_cb,
                    )
                else:
                    _, variant_report = render_variant(
                        source_path,
                        out_path,
                        entry.config,
                        variant_number=entry.variant_number,
                        label=entry.label,
                    )
                entry.output_path = str(out_path)
                entry.status = "ready"
                entry.analytics = variant_report
                report.variants.append(variant_report)
            except Exception as exc:
                logger.exception("variant %s failed", entry.variant_number)
                entry.status = "failed"
                entry.error = str(exc)
                report.variants.append(
                    VariantRenderReport(
                        variant_number=entry.variant_number,
                        label=entry.label,
                        status="failed",
                        error=str(exc),
                    )
                )
            if progress_callback:
                progress_callback((index + 1) / total * 100.0)

        report.total_render_time_seconds = round(time.perf_counter() - job_t0, 3)

        manifest_path = output_dir / "manifest.json"
        manifest_path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")

        report_path = output_dir / "processing_report.json"
        report_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")

        return manifest, report


def load_manifest(path: Path) -> JobManifest:
    data = json.loads(path.read_text(encoding="utf-8"))
    return JobManifest.model_validate(data)