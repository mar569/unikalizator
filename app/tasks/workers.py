from __future__ import annotations

import logging

from app.database.repositories import JobRepository
from app.database.session import session_scope
from app.services.notify_service import notify_job_completed
from app.services.video_service import VideoService
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


def _fail_job(job_id: int, message: str) -> None:
    from app.database.models import JobStatusEnum

    try:
        with session_scope() as session:
            jobs = JobRepository(session)
            job = jobs.get(job_id)
            if job and job.status not in {
                JobStatusEnum.COMPLETED,
                JobStatusEnum.FAILED,
                JobStatusEnum.CANCELLED,
            }:
                jobs.set_status(job, JobStatusEnum.FAILED, error_message=message[:2000])
                jobs.add_log(job_id, "ERROR", message[:500])
                session.commit()
    except Exception:
        logger.exception("could not mark job %s failed", job_id)


@celery_app.task(name="reels.health_check")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "reels_unique_studio_worker"}


@celery_app.task(
    name="reels.process_video_job",
    bind=True,
    max_retries=None,
    acks_late=True,
)
def process_video_job(self, job_id: int) -> dict[str, str]:
    logger.info(
        "celery: start process_video_job id=%s celery_task=%s",
        job_id,
        self.request.id,
    )
    telegram_id: int | None = None

    from app.services.job_recovery import recover_stale_jobs
    from app.services.maintenance import check_disk_space, cleanup_temp_files

    with session_scope() as session:
        recovered = recover_stale_jobs(session, exclude_job_id=job_id)
        if recovered:
            session.commit()
            logger.info("recovered %s stale job(s) before id=%s", recovered, job_id)

    disk = check_disk_space()
    if not disk["ok"]:
        raise RuntimeError(f"Low disk space on storage: {disk['free_gb']} GB free")

    from app.core.job_lock import job_process_lock

    try:
        with job_process_lock(job_id) as acquired:
            if not acquired:
                logger.info("job %s skipped: another worker task holds the lock", job_id)
                return {"status": "skipped", "job_id": str(job_id)}
            with session_scope() as session:
                jobs = JobRepository(session)
                job = jobs.get(job_id)
                if not job:
                    return {"status": "missing"}
                telegram_id = job.user.telegram_id
                VideoService(session).run_job(job_id)
                session.refresh(job)
    except (ConnectionError, TimeoutError, OSError) as exc:
        from app.core.config import get_settings

        max_retries = get_settings().celery_task_max_retries
        if self.request.retries >= max_retries:
            _fail_job(job_id, str(exc))
            raise
        logger.warning("Transient error job %s: %s", job_id, exc)
        raise self.retry(exc=exc, countdown=min(60, 2**self.request.retries)) from exc
    except Exception as exc:
        logger.exception("job %s worker error", job_id)
        _fail_job(job_id, str(exc))
        raise
    finally:
        cleanup_temp_files()

    if telegram_id is not None:
        with session_scope() as session:
            job = JobRepository(session).get(job_id)
            if job:
                notify_job_completed(telegram_id, job)

    return {"status": "done", "job_id": str(job_id)}