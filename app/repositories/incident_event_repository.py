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
