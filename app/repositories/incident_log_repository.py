from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import IncidentLog


class IncidentLogRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    # Create/Ingest log
    async def create(self, log: IncidentLog) -> IncidentLog:
        self.db.add(log)

        await self.db.flush()

        return log

    # Retieve Logs for incident
    async def get_logs_by_incidents(
        self, incident_id: UUID, limit: int, offset: int, level: str | None = None
    ) -> tuple[list[IncidentLog], int]:
        # Construct filters
        filters = [IncidentLog.incident_id == incident_id]

        if level is not None:
            filters.append(IncidentLog.level == level)

        # Fetch total matching record before pagination
        count_query = select(func.count()).select_from(IncidentLog).where(*filters)
        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()

        # Fetch Paginated result
        query = (
            select(IncidentLog)
            .where(*filters)
            .order_by(
                IncidentLog.logged_at.desc().nulls_last(),
                IncidentLog.created_at.desc(),
                IncidentLog.id.desc(),
            )
            .limit(limit)
            .offset(offset)
        )

        result = await self.db.execute(query)
        logs = list(result.scalars().all())

        return logs, total
