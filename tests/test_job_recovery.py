from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from app.database.models import JobStatusEnum
from app.services.job_recovery import recover_stale_jobs


def test_recover_stale_zero_progress_job() -> None:
    session = MagicMock()
    stale_job = MagicMock()
    stale_job.id = 3
    stale_job.status = JobStatusEnum.PROCESSING
    stale_job.progress = 0.0
    stale_job.celery_task_id = "old-task"
    stale_job.started_at = datetime.now(timezone.utc) - timedelta(minutes=10)

    jobs = MagicMock()
    jobs.list_stale_jobs.return_value = [stale_job]

    with patch("app.services.job_recovery.JobRepository", return_value=jobs), patch(
        "app.services.job_recovery.process_video_job"
    ) as delay_mock:
        delay_mock.delay.return_value = MagicMock(id="new-task")
        with patch("app.tasks.celery_app.celery_app") as celery_app:
            n = recover_stale_jobs(session, zero_progress_minutes=3)

    assert n == 1
    jobs.reset_for_requeue.assert_called_once_with(stale_job)
    delay_mock.delay.assert_called_once_with(3)
    jobs.set_celery_task_id.assert_called_once_with(stale_job, "new-task")
    celery_app.control.revoke.assert_called_once()