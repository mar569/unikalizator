from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field

from app.schemas.render_report import VariantRenderReport
from app.schemas.template import TemplateConfig


class JobStatus(StrEnum):
    PENDING = "PENDING"
    QUEUED = "QUEUED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    PARTIALLY_COMPLETED = "PARTIALLY_COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class VariantManifestEntry(BaseModel):
    variant_number: int = Field(ge=1, le=5)
    label: str
    output_path: str | None = None
    config: TemplateConfig
    status: str = "pending"
    error: str | None = None
    analytics: VariantRenderReport | None = None


class JobManifest(BaseModel):
    job_id: int
    source_file: str
    template_name: str | None
    variants: list[VariantManifestEntry]