from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import IncidentEvent


class IncidentEventRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    # Create Incident event lifecycle
    async def create(self, event: IncidentEvent) -> IncidentEvent:
        self.db.add(event)

        await self.db.flush()

        return event

    # Retrieve events for incident
    async def get_events_by_incident(
        self, incident_id: UUID, limit: int, offset: int, event_type: str | None = None
    ) -> tuple[list[IncidentEvent], int]:
        filters = [IncidentEvent.incident_id == incident_id]

        if event_type is not None:
            filters.append(IncidentEvent.event_type == event_type)

        # Fetch total matching records
        count_query = select(func.count()).select_from(IncidentEvent).where(*filters)
        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()

        # Fetch paginated result
        query = (
            select(IncidentEvent)
            .where(*filters)
            .order_by(IncidentEvent.created_at.desc(), IncidentEvent.id.desc())
            .limit(limit)
            .offset(offset)
        )

        result = await self.db.execute(query)
        events = list(result.scalars().all())

        return events, total
