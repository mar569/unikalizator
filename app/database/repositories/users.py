from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import User


class UserRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_telegram_id(self, telegram_id: int) -> User | None:
        return self._session.scalar(select(User).where(User.telegram_id == telegram_id))

    def get_or_create(self, telegram_id: int, username: str | None) -> User:
        user = self.get_by_telegram_id(telegram_id)
        if user:
            if username and user.username != username:
                user.username = username
            return user
        user = User(telegram_id=telegram_id, username=username)
        self._session.add(user)
        self._session.flush()
        return user