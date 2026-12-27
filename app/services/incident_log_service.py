from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decorators import transactional
from app.core.exceptions import IncidentNotFoundError
from app.models import IncidentLog
from app.repositories import IncidentLogRepository, IncidentRepository
from app.schemas.incident_log import IncidentLogCreate


class IncidentLogService:
    def __init__(self, db: AsyncSession):
        self.db = db

        self.incident_repository = IncidentRepository(db)
        self.log_repository = IncidentLogRepository(db)

    # Create/Ingestion log service
    @transactional
    async def create_log(
        self, incident_id: UUID, data: IncidentLogCreate
    ) -> IncidentLog:
        incident = await self.incident_repository.get_by_id(incident_id)

        if incident is None:
            raise IncidentNotFoundError(incident_id)

        log = IncidentLog(incident_id=incident_id, **data.model_dump())

        created_log = await self.log_repository.create(log)

        return created_log

    # Retrieve logs for incident
    async def get_incident_logs(
        self,
        incident_id: UUID,
        limit: int = 50,
        offset: int = 0,
        level: str | None = None,
    ) -> tuple[list[IncidentLog], int]:
        incident = await self.incident_repository.get_by_id(incident_id)

        if incident is None:
            raise IncidentNotFoundError(incident_id)

        logs, total = await self.log_repository.get_logs_by_incidents(
            incident_id=incident_id, limit=limit, offset=offset, level=level
        )

        return logs, total
