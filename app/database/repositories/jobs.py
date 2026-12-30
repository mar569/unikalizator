from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database.models import JobStatusEnum, OutputFile, ProcessingJob, ProcessingLog


class JobRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(
        self,
        *,
        user_id: int,
        template_id: int | None,
        source_file: str,
        source_filename: str,
        variants_count: int,
        processing_profile: str | None = None,
    ) -> ProcessingJob:
        job = ProcessingJob(
            user_id=user_id,
            template_id=template_id,
            processing_profile=processing_profile,
            source_file=source_file,
            source_filename=source_filename,
            variants_count=variants_count,
            status=JobStatusEnum.PENDING,
        )
        self._session.add(job)
        self._session.flush()
        return job

    def get(self, job_id: int, user_id: int | None = None) -> ProcessingJob | None:
        stmt = select(ProcessingJob).options(
            selectinload(ProcessingJob.outputs),
            selectinload(ProcessingJob.logs),
            selectinload(ProcessingJob.template),
            selectinload(ProcessingJob.user),
        )
        stmt = stmt.where(ProcessingJob.id == job_id)
        if user_id is not None:
            stmt = stmt.where(ProcessingJob.user_id == user_id)
        return self._session.scalar(stmt)

    def list_for_user(self, user_id: int, *, limit: int = 20) -> list[ProcessingJob]:
        stmt = (
            select(ProcessingJob)
            .options(selectinload(ProcessingJob.outputs), selectinload(ProcessingJob.template))
            .where(ProcessingJob.user_id == user_id)
            .order_by(ProcessingJob.created_at.desc())
            .limit(limit)
        )
        return list(self._session.scalars(stmt))

    def find_active_duplicate(
        self,
        user_id: int,
        source_file: str,
        *,
        within_seconds: int = 180,
    ) -> ProcessingJob | None:
        since = datetime.now(timezone.utc) - timedelta(seconds=within_seconds)
        active = {
            JobStatusEnum.PENDING,
            JobStatusEnum.QUEUED,
            JobStatusEnum.PROCESSING,
        }
        stmt = (
            select(ProcessingJob)
            .where(
                ProcessingJob.user_id == user_id,
                ProcessingJob.source_file == source_file,
                ProcessingJob.status.in_(active),
                ProcessingJob.created_at >= since,
            )
            .order_by(ProcessingJob.created_at.desc())
            .limit(1)
        )
        return self._session.scalar(stmt)

    def set_status(
        self,
        job: ProcessingJob,
        status: JobStatusEnum,
        *,
        error_message: str | None = None,
        progress: float | None = None,
    ) -> None:
        job.status = status
        if error_message is not None:
            job.error_message = error_message
        if progress is not None:
            job.progress = progress
        now = datetime.now(timezone.utc)
        if status == JobStatusEnum.PROCESSING and job.started_at is None:
            job.started_at = now
        if status in {
            JobStatusEnum.COMPLETED,
            JobStatusEnum.PARTIALLY_COMPLETED,
            JobStatusEnum.FAILED,
            JobStatusEnum.CANCELLED,
        }:
            job.completed_at = now
        self._session.flush()

    def add_log(self, job_id: int, level: str, message: str) -> None:
        self._session.add(ProcessingLog(job_id=job_id, level=level, message=message))
        self._session.flush()

    def add_output(self, output: OutputFile) -> OutputFile:
        self._session.add(output)
        self._session.flush()
        return output

    def reset_for_requeue(self, job: ProcessingJob) -> None:
        """Сброс зависшей задачи перед повторной постановкой в Celery."""
        job.status = JobStatusEnum.QUEUED
        job.progress = 0.0
        job.error_message = None
        job.started_at = None
        job.completed_at = None
        job.celery_task_id = None
        self._session.flush()

    def list_stale_jobs(
        self,
        *,
        zero_progress_minutes: int,
        queued_minutes: int,
        exclude_job_id: int | None = None,
    ) -> list[ProcessingJob]:
        now = datetime.now(timezone.utc)
        zero_cutoff = now - timedelta(minutes=zero_progress_minutes)
        queued_cutoff = now - timedelta(minutes=queued_minutes)
        encode_stuck_cutoff = now - timedelta(minutes=45)
        stmt = select(ProcessingJob).where(
            (
                (ProcessingJob.status == JobStatusEnum.PROCESSING)
                & (ProcessingJob.progress < 1.0)
                & ProcessingJob.started_at.isnot(None)
                & (ProcessingJob.started_at < zero_cutoff)
            )
            | (
                (ProcessingJob.status == JobStatusEnum.QUEUED)
                & (ProcessingJob.created_at < queued_cutoff)
            )
            | (
                (ProcessingJob.status == JobStatusEnum.PROCESSING)
                & ProcessingJob.started_at.is_(None)
                & (ProcessingJob.created_at < zero_cutoff)
            )
            | (
                (ProcessingJob.status == JobStatusEnum.PROCESSING)
                & (ProcessingJob.progress >= 1.0)
                & (ProcessingJob.progress < 100.0)
                & ProcessingJob.started_at.isnot(None)
                & (ProcessingJob.started_at < encode_stuck_cutoff)
            )
        )
        if exclude_job_id is not None:
            stmt = stmt.where(ProcessingJob.id != exclude_job_id)
        return list(self._session.scalars(stmt))

    def set_celery_task_id(self, job: ProcessingJob, task_id: str) -> None:
        job.celery_task_id = task_id
        self._session.flush()

    def set_manifest_path(self, job: ProcessingJob, path: str) -> None:
        job.manifest_path = path
        self._session.flush()