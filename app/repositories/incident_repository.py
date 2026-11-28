import uuid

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
    async def get_by_id(self, incident_id: uuid.UUID) -> Incident | None:
        return await self.db.get(Incident, incident_id)
