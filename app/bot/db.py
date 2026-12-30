from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import TypeVar

from sqlalchemy.orm import Session

from app.database.session import session_scope

T = TypeVar("T")


def run_in_session(func: Callable[[Session], T]) -> T:
    with session_scope() as session:
        result = func(session)
        if asyncio.iscoroutine(result):
            raise TypeError(
                "run_db: use synchronous `def` for session callbacks, not `async def`"
            )
        return result


async def run_db(func: Callable[[Session], T]) -> T:
    return await asyncio.to_thread(run_in_session, func)