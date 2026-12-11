import uuid
from datetime import UTC, datetime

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
        query = select(Incident).where(
            Incident.id == incident_id, Incident.deleted_at.is_(None)
        )

        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    # Update Incident by Id
    async def update(self, incident: Incident, updates: dict) -> Incident:
        for field, value in updates.items():
            setattr(incident, field, value)

        await self.db.flush()

        # Reload database-generated values, such as updated_at.
        await self.db.refresh(incident)

        return incident

    # Update Incident status
    async def update_status(
        self, incident: Incident, status: str, resolved_at: datetime | None
    ) -> Incident:
        incident.status = status
        incident.resolved_at = resolved_at

        await self.db.flush()
        await self.db.refresh(incident)

        return incident

    # Delete Incident :: Soft delete
    async def soft_delete(self, incident: Incident) -> None:
        incident.deleted_at = datetime.now(UTC)

        await self.db.flush()

    # Get all incidents with pagination
    async def get_all(self, limit: int, offset: int) -> tuple[list[Incident], int]:
        # 1. fetch paginated incidents
        query = (
            select(Incident)
            .where(Incident.deleted_at.is_(None))
            .order_by(Incident.created_at.desc(), Incident.id.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.db.execute(query)

        incidents = list(result.scalars().all())

        # 2. get all incidents count
        count_query = (
            select(func.count())
            .select_from(Incident)
            .where(Incident.deleted_at.is_(None))
        )

        total = await self.db.execute(count_query)

        return incidents, total.scalar_one() or 0
