from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class IncidentEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    incident_id: UUID
    event_type: str
    old_value: str | None
    new_value: str | None
    details: str | None
    actor: str | None
    created_at: datetime


class IncidentEventListResponse(BaseModel):
    items: list[IncidentEventResponse]
    total: int
    limit: int
    offset: int
