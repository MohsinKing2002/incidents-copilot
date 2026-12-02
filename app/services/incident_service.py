from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import IncidentNotFoundError
from app.models import Incident, IncidentEvent
from app.repositories import IncidentEventRepository, IncidentRepository
from app.schemas.incident import IncidentCreate


class IncidentService:
    def __init__(self, db: AsyncSession):
        self.db = db

        self.incident_repository = IncidentRepository(db)
        self.event_repository = IncidentEventRepository(db)

    # Create Incident and Inital lifecycle event
    async def create_incident(
        self, data: IncidentCreate, actor: str | None = None
    ) -> Incident:
        # context manger: for automatic commit/rollback
        async with self.db.begin():
            # 1. construct the orm obj from validated input
            incident = Incident(**data.model_dump(), status="open")

            # 2. create incident
            created_incident = await self.incident_repository.create(incident)

            # 3. create initial lifecycle event
            initial_event = IncidentEvent(
                incident_id=created_incident.id,
                event_type="incident_created",
                old_value=None,
                new_value=created_incident.status,
                details="Incident Created",
                actor=actor or "System",
            )

            await self.event_repository.create(initial_event)

        return created_incident

    # Get Incident by ID
    async def get_incident_by_id(self, incident_id: UUID) -> Incident:
        incident = await self.incident_repository.get_by_id(incident_id)

        if incident is None:
            raise IncidentNotFoundError(incident_id)

        return incident

    # Get All incidents with pagination
    async def get_all_incidents(
        self, limit: int, offset: int
    ) -> tuple[list[Incident], int]:
        incidents, total = await self.incident_repository.get_all(
            limit=limit, offset=offset
        )

        return incidents, total
