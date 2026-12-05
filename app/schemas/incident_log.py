from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class IncidentLogCreate(BaseModel):
    message: str = Field(min_length=1)
    source: str | None = Field(default=None, max_length=100)
    level: str | None = Field(default=None, max_length=20)
    logged_at: datetime | None = None


class IncidentLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    incident_id: UUID
    message: str
    source: str | None
    level: str | None
    logged_at: datetime | None
    created_at: datetime


class IncidentLogListResponse(BaseModel):
    items: list[IncidentLogResponse]
    total: int
    limit: int
    offset: int
