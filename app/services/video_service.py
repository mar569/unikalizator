from __future__ import annotations

import logging
from pathlib import Path

from sqlalchemy.orm import Session

from app.database.models import JobStatusEnum, OutputFile, OutputFileStatus
from app.database.repositories import JobRepository
from app.schemas.processing_profile import ProcessingProfile
from app.services.storage_service import StorageService
from app.services.template_service import TemplateService
from app.services.variation_service import build_variant_configs, build_variants_for_profile
from app.video_engine.pipeline import VideoPipeline

logger = logging.getLogger(__name__)


class VideoService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._jobs = JobRepository(session)
        self._templates = TemplateService(session)
        self._storage = StorageService()
        self._pipeline = VideoPipeline()

    def run_job(self, job_id: int) -> None:
        job = self._jobs.get(job_id)
        if not job:
            raise ValueError(f"job {job_id} not found")

        if job.status in {JobStatusEnum.COMPLETED, JobStatusEnum.CANCELLED}:
            logger.info("job %s skip run, status=%s", job_id, job.status)
            return
        if job.status == JobStatusEnum.PROCESSING:
            logger.warning("job %s recovery re-run (was PROCESSING)", job_id)

        self._jobs.set_status(job, JobStatusEnum.PROCESSING, progress=1.0)
        self._jobs.add_log(job_id, "INFO", "Processing started")
        self._session.commit()
        logger.info(
            "job %s PROCESSING source=%s variants=%s",
            job_id,
            job.source_file,
            job.variants_count,
        )

        profile: ProcessingProfile | None = None
        template_name: str | None = None
        if job.processing_profile:
            try:
                profile = ProcessingProfile(job.processing_profile)
            except ValueError:
                self._jobs.set_status(
                    job,
                    JobStatusEnum.FAILED,
                    error_message=f"Unknown profile: {job.processing_profile}",
                )
                self._session.commit()
                return
            variants = build_variants_for_profile(
                profile,
                job.variants_count,
                source_label=job.source_filename,
                job_id=job_id,
            )
            template_name = profile.value
        else:
            template = job.template
            if not template:
                self._jobs.set_status(job, JobStatusEnum.FAILED, error_message="Template missing")
                self._session.commit()
                return
            base_config = self._templates.load_config(template)
            variants = build_variant_configs(base_config, job.variants_count)
            template_name = template.name

        source_path = Path(job.source_file)
        if not source_path.is_file():
            self._jobs.set_status(
                job,
                JobStatusEnum.FAILED,
                error_message=f"Исходник не найден на сервере: {source_path}",
            )
            self._session.commit()
            return

        output_dir = self._storage.output_dir_for_job(job_id)

        def on_progress(value: float) -> None:
            self._jobs.set_status(job, JobStatusEnum.PROCESSING, progress=value)
            self._session.commit()

        try:
            manifest, _report = self._pipeline.process_variants(
                job_id=job_id,
                source_path=source_path,
                output_dir=output_dir,
                variants=variants,
                progress_callback=on_progress,
                template_name=template_name,
                processing_profile=profile,
            )
        except Exception as exc:
            logger.exception("job %s pipeline failed", job_id)
            self._jobs.set_status(job, JobStatusEnum.FAILED, error_message=str(exc))
            self._jobs.add_log(job_id, "ERROR", str(exc))
            self._session.commit()
            self._storage.cleanup_job_temp(job_id)
            return

        success = 0
        for entry in manifest.variants:
            output = OutputFile(
                job_id=job_id,
                variant_number=entry.variant_number,
                file_path=entry.output_path or "",
                status=OutputFileStatus.READY if entry.status == "ready" else OutputFileStatus.FAILED,
                error_message=entry.error,
            )
            if entry.output_path and Path(entry.output_path).is_file():
                from app.video_engine.probe import probe_video

                info = probe_video(Path(entry.output_path))
                output.file_size = Path(entry.output_path).stat().st_size
                output.duration = info.duration
                output.width = info.width
                output.height = info.height
            self._jobs.add_output(output)
            if entry.status == "ready":
                success += 1

        manifest_file = output_dir / "manifest.json"
        self._jobs.set_manifest_path(job, str(manifest_file))

        if success == 0:
            status = JobStatusEnum.FAILED
        elif success < job.variants_count:
            status = JobStatusEnum.PARTIALLY_COMPLETED
        else:
            status = JobStatusEnum.COMPLETED

        self._jobs.set_status(job, status, progress=100.0)
        self._jobs.add_log(job_id, "INFO", f"Finished with status {status.value}")
        self._session.commit()
        self._storage.cleanup_job_temp(job_id)

    def validate_source_file(self, path: Path) -> None:
        from app.video_engine.probe import probe_video

        settings = self._storage._settings
        if not path.is_file():
            raise FileNotFoundError("file not found")
        size = path.stat().st_size
        if size > settings.max_video_size_bytes:
            raise ValueError(f"file too large (max {settings.max_video_size_mb} MB)")
        info = probe_video(path)
        if info.duration > settings.max_video_duration_seconds:
            max_min = settings.max_video_duration_seconds / 60
            raise ValueError(
                f"видео слишком длинное (максимум {settings.max_video_duration_seconds} с, "
                f"≈{max_min:g} мин)"
            )
        if info.width <= 0 or info.height <= 0:
            raise ValueError("invalid video dimensions")