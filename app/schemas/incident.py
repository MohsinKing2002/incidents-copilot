import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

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


class IncidentUpdate(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    title: str | None = Field(default=None, min_length=1)
    description: str | None = None
    service_name: str | None = Field(default=None, min_length=1)
    environment: Environment | None = None
    severity: Severity | None = None
    source: str | None = None

    @model_validator(mode="before")
    @classmethod
    def validate_non_nullable_fields(cls, data):
        if isinstance(data, dict):
            non_nullable_fields = {"title", "service_name", "environment", "severity"}

            for field in non_nullable_fields:
                if field in data and data[field] is None:
                    raise ValueError(f"{field} cannot be null")

        return data

    @model_validator(mode="after")
    def validate_at_least_one_field(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")

        return self
