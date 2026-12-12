from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import IncidentNotFoundError, InvalidIncidentTransitionError
from app.core.incident_lifecycle import ALLOWED_TRANSITIONS
from app.models import Incident, IncidentEvent
from app.repositories import IncidentEventRepository, IncidentRepository
from app.schemas.incident import IncidentCreate, IncidentUpdate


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

    # Update Incident by ID
    async def update_incident(
        self, incident_id: UUID, data: IncidentUpdate, actor: str | None = None
    ) -> Incident:
        updates = data.model_dump(exclude_unset=True)

        async with self.db.begin():
            incident = await self.incident_repository.get_by_id(incident_id)

            if incident is None:
                raise IncidentNotFoundError(incident_id)

            # Identify fields whose values actually changed. and Ignore 'status' update
            changes = {
                field: (getattr(incident, field), new_val)
                for field, new_val in updates.items()
                if getattr(incident, field) != new_val and field != "status"
            }

            if changes:
                updated_values = {
                    field: new_val for field, (_, new_val) in changes.items()
                }

                updated_incident = await self.incident_repository.update(
                    incident=incident, updates=updated_values
                )

                # Create one audit event for every changed fields
                for field, (old_val, new_val) in changes.items():
                    event = IncidentEvent(
                        incident_id=updated_incident.id,
                        event_type="incident_updated",
                        old_value=str(old_val) if old_val is not None else None,
                        new_value=str(new_val) if new_val is not None else None,
                        details=f"{field} updated",
                        actor=actor or "System",
                    )

                    await self.event_repository.create(event)

        return incident

    # Update incident status - status transition
    async def transition_status(
        self, incident_id: UUID, requested_status: str, actor: str | None = None
    ) -> Incident:
        async with self.db.begin():
            incident = await self.incident_repository.get_by_id(incident_id)

            if incident is None:
                raise IncidentNotFoundError(incident_id)

            current_status = incident.status
            allowed_statuses = ALLOWED_TRANSITIONS.get(current_status, set())

            # invalid status transition
            if requested_status not in allowed_statuses:
                raise InvalidIncidentTransitionError(
                    current_status=current_status, requested_status=requested_status
                )

            # maintain resolved at based on lifecyle transition
            resolved_at = incident.resolved_at

            if requested_status == "resolved":
                resolved_at = datetime.now(UTC)

            elif current_status == "resolved" and requested_status == "investigating":
                resolved_at = None

            updated_incident = await self.incident_repository.update_status(
                incident=incident, status=requested_status, resolved_at=resolved_at
            )

            # create a event
            await self.event_repository.create(
                IncidentEvent(
                    incident_id=incident_id,
                    event_type="incident_status_changed",
                    old_value=current_status,
                    new_value=requested_status,
                    details=f"Status changed from {current_status} to {requested_status}",
                    actor=actor or "System",
                )
            )
        return updated_incident

    # Delete Incident :: soft delete
    async def delete_incident(
        self, incident_id: UUID, actor: str | None = None
    ) -> None:
        async with self.db.begin():
            incident = await self.incident_repository.get_by_id(incident_id)

            if incident is None:
                raise IncidentNotFoundError(incident_id)

            event = IncidentEvent(
                incident_id=incident.id,
                event_type="incident_deleted",
                old_value=None,
                new_value=None,
                details="Incident soft deleted",
                actor=actor or "System",
            )

            await self.event_repository.create(event)

            await self.incident_repository.soft_delete(incident)

    # Get All incidents with pagination
    async def get_all_incidents(
        self, limit: int, offset: int
    ) -> tuple[list[Incident], int]:
        incidents, total = await self.incident_repository.get_all(
            limit=limit, offset=offset
        )

        return incidents, total
