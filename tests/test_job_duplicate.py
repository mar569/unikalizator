from __future__ import annotations

from unittest.mock import MagicMock, patch

from app.services.job_service import JobService


def test_create_returns_existing_active_job() -> None:
    session = MagicMock()
    existing = MagicMock()
    existing.id = 42

    jobs = MagicMock()
    jobs.find_active_duplicate.return_value = existing
    service = JobService(session)
    service._jobs = jobs

    with patch("app.services.job_service.process_video_job"):
        job = service.create_and_enqueue(
            user_id=1,
            telegram_id=99,
            processing_profile="medium",
            source_path="/data/in/a.mp4",
            source_filename="a.mp4",
            variants_count=2,
        )

    assert job.id == 42
    jobs.create.assert_not_called()