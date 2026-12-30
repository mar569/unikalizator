from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from app.database.models import JobStatusEnum
from app.database.repositories import JobRepository
from app.services.storage_service import StorageService
from app.tasks.workers import process_video_job


class JobService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._jobs = JobRepository(session)
        self._storage = StorageService()

    def create_and_enqueue(
        self,
        *,
        user_id: int,
        telegram_id: int,
        source_path: str,
        source_filename: str,
        variants_count: int,
        template_id: int | None = None,
        processing_profile: str | None = None,
    ):
        if not template_id and not processing_profile:
            raise ValueError("template_id or processing_profile required")

        duplicate = self._jobs.find_active_duplicate(user_id, source_path)
        if duplicate:
            self._jobs.add_log(
                duplicate.id,
                "INFO",
                "Ignored duplicate enqueue request for same source file",
            )
            self._session.commit()
            return duplicate

        job = self._jobs.create(
            user_id=user_id,
            template_id=template_id,
            processing_profile=processing_profile,
            source_file=source_path,
            source_filename=source_filename,
            variants_count=variants_count,
        )
        self._jobs.set_status(job, JobStatusEnum.QUEUED)
        self._session.commit()

        async_result = process_video_job.delay(job.id)
        self._jobs.set_celery_task_id(job, async_result.id)
        self._jobs.add_log(job.id, "INFO", f"Queued celery task {async_result.id}")
        self._session.commit()
        return job

    def get_job(self, job_id: int, user_id: int):
        return self._jobs.get(job_id, user_id)

    def list_history(self, user_id: int, *, limit: int = 15):
        return self._jobs.list_for_user(user_id, limit=limit)

    def cancel_job(self, job_id: int, user_id: int) -> bool:
        job = self._jobs.get(job_id, user_id)
        if not job:
            return False
        if job.status in {JobStatusEnum.COMPLETED, JobStatusEnum.FAILED, JobStatusEnum.CANCELLED}:
            return False
        if job.celery_task_id:
            from app.tasks.celery_app import celery_app

            celery_app.control.revoke(job.celery_task_id, terminate=True, signal="SIGTERM")
        self._jobs.set_status(job, JobStatusEnum.CANCELLED, error_message="Cancelled by user")
        self._jobs.add_log(job.id, "INFO", "Cancelled by user")
        self._session.commit()
        return True

    def rerender_from_job(
        self,
        job_id: int,
        user_id: int,
        *,
        processing_profile: str | None = None,
        variants_count: int | None = None,
    ):
        """Новая задача с тем же исходником (другая сила / повтор после просмотра результата)."""
        job = self._jobs.get(job_id, user_id)
        if not job:
            return None
        profile = processing_profile or job.processing_profile
        template_id = job.template_id if not profile else None
        if not template_id and not profile:
            return None
        if not Path(job.source_file).is_file():
            return None
        count = variants_count if variants_count is not None else job.variants_count
        return self.create_and_enqueue(
            user_id=user_id,
            telegram_id=job.user.telegram_id,
            source_path=job.source_file,
            source_filename=job.source_filename,
            variants_count=count,
            template_id=template_id,
            processing_profile=profile,
        )

    def restart_job(self, job_id: int, user_id: int):
        """Повторно поставить ту же задачу в очередь (без дубля #4 при зависшем PROCESSING)."""
        from app.database.models import JobStatusEnum

        job = self._jobs.get(job_id, user_id)
        if not job or (not job.template_id and not job.processing_profile):
            return None
        if job.status in {
            JobStatusEnum.COMPLETED,
            JobStatusEnum.FAILED,
            JobStatusEnum.PARTIALLY_COMPLETED,
            JobStatusEnum.CANCELLED,
        }:
            return self.rerender_from_job(job_id, user_id)
        if not Path(job.source_file).is_file():
            self._jobs.set_status(
                job,
                JobStatusEnum.FAILED,
                error_message="Исходник не найден на сервере — загрузите файл снова",
            )
            self._session.commit()
            return None
        if job.celery_task_id:
            from app.tasks.celery_app import celery_app

            celery_app.control.revoke(job.celery_task_id, terminate=True, signal="SIGTERM")
        self._jobs.reset_for_requeue(job)
        async_result = process_video_job.delay(job.id)
        self._jobs.set_celery_task_id(job, async_result.id)
        self._jobs.add_log(job.id, "INFO", f"Restarted by user, celery {async_result.id}")
        self._session.commit()
        return job

    def requeue_job(self, job_id: int, user_id: int):
        """Совместимость: всегда перезапуск той же записи в БД."""
        return self.restart_job(job_id, user_id)

    def delete_job_outputs(self, job_id: int, user_id: int) -> bool:
        job = self._jobs.get(job_id, user_id)
        if not job:
            return False
        self._storage.delete_output_job(job_id)
        self._jobs.add_log(job_id, "INFO", "Output files deleted")
        self._session.commit()
        return True