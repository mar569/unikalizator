from __future__ import annotations

from aiogram import Dispatcher

from app.bot.handlers import history, processing, settings, start, templates, upload


def setup_routers(dp: Dispatcher) -> None:
    dp.include_router(start.router)
    dp.include_router(upload.router)
    dp.include_router(templates.router)
    dp.include_router(history.router)
    dp.include_router(settings.router)
    dp.include_router(processing.router)