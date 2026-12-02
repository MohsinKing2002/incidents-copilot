import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Incident


class IncidentRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    # Create Incident
    async def create(self, incident: Incident) -> Incident:
        self.db.add(incident)

        await self.db.flush()

        return incident

    # Get Incident by Id
    async def get_by_id(self, incident_id: uuid.UUID) -> Incident:
        return await self.db.get(Incident, incident_id)

    # Get all incidents with pagination
    async def get_all(self, limit: int, offset: int) -> tuple[list[Incident], int]:
        # 1. fetch paginated incidents
        query = (
            select(Incident)
            .order_by(Incident.created_at.desc(), Incident.id.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.db.execute(query)

        incidents = list(result.scalars().all())

        # 2. get all incidents count
        count_query = select(func.count()).select_from(Incident)

        total = await self.db.execute(count_query)

        return incidents, total.scalar_one() or 0
