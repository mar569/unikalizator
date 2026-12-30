from __future__ import annotations

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "reels_unique_studio",
    broker=settings.effective_celery_broker_url,
    backend=settings.effective_celery_result_backend,
    include=["app.tasks.workers"],
)

celery_app.conf.update(
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    worker_concurrency=settings.effective_worker_concurrency,
    timezone="UTC",
    enable_utc=True,
    result_expires=86400,
)

from celery.signals import worker_ready  # noqa: E402


@worker_ready.connect
def _recover_jobs_on_worker_start(sender=None, **kwargs) -> None:
    from app.database.session import session_scope
    from app.services.job_recovery import recover_stale_jobs

    with session_scope() as session:
        recovered = recover_stale_jobs(session)
        if recovered:
            session.commit()