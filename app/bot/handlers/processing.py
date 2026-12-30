from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery

from app.bot.db import run_db
from app.database.repositories import UserRepository
from app.services.job_service import JobService

router = Router(name="processing")


@router.callback_query(F.data.startswith("job:status:"))
async def job_status(callback: CallbackQuery) -> None:
    job_id = int(callback.data.split(":")[-1])

    async def load(session):
        user = UserRepository(session).get_or_create(
            callback.from_user.id,
            callback.from_user.username,
        )
        return JobService(session).get_job(job_id, user.id)

    job = await run_db(load)
    if not job:
        await callback.answer("Задача не найдена", show_alert=True)
        return
    await callback.answer(f"#{job.id}: {job.status.value} ({int(job.progress)}%)", show_alert=True)