from __future__ import annotations

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.database.models import Template


class TemplateRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_for_user(self, user_id: int, *, active_only: bool = True) -> list[Template]:
        stmt = select(Template).where(Template.user_id == user_id).order_by(Template.updated_at.desc())
        if active_only:
            stmt = stmt.where(Template.is_active.is_(True))
        return list(self._session.scalars(stmt))

    def get(self, template_id: int, user_id: int) -> Template | None:
        return self._session.scalar(
            select(Template).where(Template.id == template_id, Template.user_id == user_id)
        )

    def get_default(self, user_id: int) -> Template | None:
        return self._session.scalar(
            select(Template).where(
                Template.user_id == user_id,
                Template.is_default.is_(True),
                Template.is_active.is_(True),
            )
        )

    def create(
        self,
        *,
        user_id: int,
        name: str,
        config_json: dict,
        description: str | None = None,
        is_default: bool = False,
    ) -> Template:
        if is_default:
            self._clear_default(user_id)
        template = Template(
            user_id=user_id,
            name=name,
            description=description,
            config_json=config_json,
            is_default=is_default,
        )
        self._session.add(template)
        self._session.flush()
        return template

    def update(
        self,
        template: Template,
        *,
        name: str | None = None,
        description: str | None = None,
        config_json: dict | None = None,
        is_default: bool | None = None,
    ) -> Template:
        if name is not None:
            template.name = name
        if description is not None:
            template.description = description
        if config_json is not None:
            template.config_json = config_json
            template.version += 1
        if is_default is not None:
            if is_default:
                self._clear_default(template.user_id)
            template.is_default = is_default
        self._session.flush()
        return template

    def delete(self, template: Template) -> None:
        template.is_active = False
        if template.is_default:
            template.is_default = False
        self._session.flush()

    def duplicate(self, template: Template, new_name: str) -> Template:
        return self.create(
            user_id=template.user_id,
            name=new_name,
            description=template.description,
            config_json=dict(template.config_json),
            is_default=False,
        )

    def _clear_default(self, user_id: int) -> None:
        self._session.execute(
            update(Template)
            .where(Template.user_id == user_id, Template.is_default.is_(True))
            .values(is_default=False)
        )