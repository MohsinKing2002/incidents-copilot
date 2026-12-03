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

    # Get all events
    async def get_all(self) -> tuple[list[IncidentEvent], int]:
        query = select(IncidentEvent)
        result = await self.db.execute(query)

        query_count = select(func.count()).select_from(IncidentEvent)
        counts = await self.db.execute(query_count)

        return result.scalars().all(), counts.scalar_one() or 0
