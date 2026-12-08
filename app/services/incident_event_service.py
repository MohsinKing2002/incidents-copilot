from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import IncidentNotFoundError
from app.models import IncidentEvent
from app.repositories import IncidentEventRepository, IncidentRepository


class IncidentEventService:
    def __init__(self, db: AsyncSession):
        self.db = db

        self.incident_repository = IncidentRepository(db)
        self.event_repository = IncidentEventRepository(db)

    # Retrieve events for an incident
    async def get_incident_events(
        self,
        incident_id: UUID,
        limit: int = 50,
        offset: int = 0,
        event_type: str | None = None,
    ) -> tuple[list[IncidentEvent], int]:
        # validate parent incident
        incident = await self.incident_repository.get_by_id(incident_id)

        if incident is None:
            raise IncidentNotFoundError(incident_id)

        # Retrieve associated events
        events, total = await self.event_repository.get_events_by_incident(
            incident_id=incident_id, limit=limit, offset=offset, event_type=event_type
        )

        return events, total
