from pydantic import BaseModel, ConfigDict

from app.schemas.incident import Status as IncidentStatus


class IncidentStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: IncidentStatus
