from __future__ import annotations

from sqlalchemy.orm import Session

from app.database.repositories import TemplateRepository
from app.schemas.template import TemplateConfig, default_template_config


class TemplateService:
    def __init__(self, session: Session) -> None:
        self._repo = TemplateRepository(session)

    def list_templates(self, user_id: int):
        return self._repo.list_for_user(user_id)

    def get_template(self, user_id: int, template_id: int):
        return self._repo.get(template_id, user_id)

    def parse_config(self, data: dict) -> TemplateConfig:
        return TemplateConfig.model_validate(data)

    def create(self, user_id: int, name: str, description: str | None = None) -> tuple:
        config = default_template_config(name)
        entity = self._repo.create(
            user_id=user_id,
            name=name,
            description=description,
            config_json=config.model_dump_json_compatible(),
        )
        return entity, config

    def update_config(self, template, config: TemplateConfig):
        config.version = template.version + 1
        return self._repo.update(template, config_json=config.model_dump_json_compatible())

    def rename(self, template, name: str, description: str | None = None):
        return self._repo.update(template, name=name, description=description)

    def duplicate(self, template, new_name: str):
        return self._repo.duplicate(template, new_name)

    def delete(self, template) -> None:
        self._repo.delete(template)

    def set_default(self, template) -> None:
        self._repo.update(template, is_default=True)

    def load_config(self, template) -> TemplateConfig:
        return self.parse_config(template.config_json)