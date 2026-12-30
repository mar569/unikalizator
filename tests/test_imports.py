from __future__ import annotations


def test_package_imports() -> None:
    import app  # noqa: F401
    from app.core import Settings, get_settings, setup_logging  # noqa: F401
    from app.database import get_engine, session_scope  # noqa: F401
    from app.schemas import JobStatus, TemplateConfig  # noqa: F401
    from app.tasks import celery_app  # noqa: F401

    assert JobStatus.PENDING == "PENDING"