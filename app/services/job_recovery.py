from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from app.database.repositories import JobRepository
from app.tasks.workers import process_video_job

logger = logging.getLogger(__name__)

# Воркер должен выставить progress>=1 сразу после старта run_job.
DEFAULT_ZERO_PROGRESS_STALE_MINUTES = 3
# Задача в QUEUED без движения — перепостановка (потерянный task в Redis).
DEFAULT_QUEUED_STALE_MINUTES = 15


def recover_stale_jobs(
    session: Session,
    *,
    zero_progress_minutes: int = DEFAULT_ZERO_PROGRESS_STALE_MINUTES,
    queued_minutes: int = DEFAULT_QUEUED_STALE_MINUTES,
    exclude_job_id: int | None = None,
) -> int:
    jobs = JobRepository(session)
    stale = jobs.list_stale_jobs(
        zero_progress_minutes=zero_progress_minutes,
        queued_minutes=queued_minutes,
        exclude_job_id=exclude_job_id,
    )
    recovered = 0
    for job in stale:
        old_status = job.status.value
        old_progress = job.progress
        if job.celery_task_id:
            from app.tasks.celery_app import celery_app

            celery_app.control.revoke(job.celery_task_id, terminate=True, signal="SIGTERM")
        jobs.reset_for_requeue(job)
        async_result = process_video_job.delay(job.id)
        jobs.set_celery_task_id(job, async_result.id)
        jobs.add_log(
            job.id,
            "WARNING",
            f"Auto-recovered stale job (was {old_status} {old_progress}%); celery {async_result.id}",
        )
        logger.warning(
            "recovered stale job id=%s was_status=%s progress=%s",
            job.id,
            old_status,
            old_progress,
        )
        recovered += 1
    return recovered