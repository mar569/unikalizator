from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from app.core.config import get_settings
from app.core.security import resolve_safe_path


class StorageService:
    def __init__(self) -> None:
        self._settings = get_settings()
        self._settings.ensure_storage_dirs()

    def input_path_for_user(self, telegram_id: int, filename: str) -> Path:
        safe_name = self._safe_filename(filename)
        user_dir = self._settings.input_dir / str(telegram_id)
        user_dir.mkdir(parents=True, exist_ok=True)
        resolved = resolve_safe_path(str(user_dir), safe_name)
        if resolved is None:
            safe_name = f"{uuid.uuid4().hex}.mp4"
            resolved = str(user_dir / safe_name)
        return Path(resolved)

    def output_dir_for_job(self, job_id: int) -> Path:
        path = self._settings.output_dir / f"job_{job_id}"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def temp_dir_for_job(self, job_id: int) -> Path:
        path = self._settings.temp_dir / f"job_{job_id}"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def cleanup_job_temp(self, job_id: int) -> None:
        path = self._settings.temp_dir / f"job_{job_id}"
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)

    def delete_output_job(self, job_id: int) -> None:
        path = self._settings.output_dir / f"job_{job_id}"
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)

    @staticmethod
    def _safe_filename(name: str) -> str:
        base = Path(name).name
        if not base or base in {".", ".."}:
            return f"{uuid.uuid4().hex}.mp4"
        return base[:200]