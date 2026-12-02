import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Environment = Literal["production", "staging", "development"]
Severity = Literal["critical", "high", "medium", "low"]
Status = Literal["open", "acknowledged", "investigating", "resolved", "closed"]


class IncidentCreate(BaseModel):
    title: str = Field(min_length=1)
    description: str | None = None
    service_name: str

    environment: Environment
    severity: Severity

    source: str | None = None


class IncidentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    description: str | None
    service_name: str

    environment: Environment
    severity: Severity
    status: Status

    source: str | None
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None


class IncidentListResponse(BaseModel):
    items: list[IncidentResponse]
    total: int
    limit: int
    offset: int
