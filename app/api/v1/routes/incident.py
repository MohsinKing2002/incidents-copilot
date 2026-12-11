from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.dependencies import get_db
from app.schemas.incident import (
    IncidentCreate,
    IncidentListResponse,
    IncidentResponse,
    IncidentUpdate,
)
from app.schemas.incident_event import IncidentEventListResponse
from app.schemas.incident_lifecycle import IncidentStatusUpdate
from app.schemas.incident_log import (
    IncidentLogCreate,
    IncidentLogListResponse,
    IncidentLogResponse,
)
from app.services import IncidentEventService, IncidentLogService, IncidentService

router = APIRouter(prefix="/incidents", tags=["Incidents"])


#  ******************** Incidents  ******************** #
# Create Incident
@router.post("", response_model=IncidentResponse, status_code=status.HTTP_201_CREATED)
async def create_incident(data: IncidentCreate, db: AsyncSession = Depends(get_db)):
    incident_service = IncidentService(db)

    incident = await incident_service.create_incident(data=data)

    return incident


# Retrieve Incident
@router.get(
    "/{incident_id}",
    response_model=IncidentResponse,
    status_code=status.HTTP_200_OK,
)
async def get_incident_by_id(incident_id: UUID, db: AsyncSession = Depends(get_db)):
    incident_service = IncidentService(db)

    incident = await incident_service.get_incident_by_id(incident_id)

    return incident


# Update Incident
@router.patch(
    "/{incident_id}",
    response_model=IncidentResponse,
    status_code=status.HTTP_200_OK,
)
async def update_incident(
    incident_id: UUID,
    data: IncidentUpdate,
    actor: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    incident_service = IncidentService(db)

    incident = await incident_service.update_incident(incident_id, data, actor)

    return incident


# Update Incident status
@router.patch(
    "/{incident_id}/status",
    response_model=IncidentResponse,
    status_code=status.HTTP_200_OK,
)
async def transition_incident_status(
    incident_id: UUID,
    data: IncidentStatusUpdate,
    actor: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    incident_service = IncidentService(db)

    incident = await incident_service.transition_status(
        incident_id=incident_id, requested_status=data.status, actor=actor
    )

    return incident


# Delete Incident
@router.delete(
    "/{incident_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_incident(
    incident_id: UUID,
    actor: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    incident_service = IncidentService(db)

    await incident_service.delete_incident(incident_id, actor)

    return Response(status_code=status.HTTP_204_NO_CONTENT)


# Retrieve all Incidents
@router.get("", response_model=IncidentListResponse, status_code=status.HTTP_200_OK)
async def get_all_incidents(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    incident_service = IncidentService(db)

    incidents, total = await incident_service.get_all_incidents(
        limit=limit, offset=offset
    )

    return IncidentListResponse(
        items=incidents, limit=limit, offset=offset, total=total
    )


#  ******************** Incident logs  ******************** #
# Create/Ingest log
@router.post(
    "/{incident_id}/logs",
    response_model=IncidentLogResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_incident_log(
    incident_id: UUID,
    data: IncidentLogCreate,
    db: AsyncSession = Depends(get_db),
):
    log_service = IncidentLogService(db)

    incident_log = await log_service.create_log(incident_id=incident_id, data=data)

    return incident_log


# Retrieve Incident logs
@router.get(
    "/{incident_id}/logs",
    response_model=IncidentLogListResponse,
    status_code=status.HTTP_200_OK,
)
async def get_incident_logs(
    incident_id: UUID,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    level: str | None = Query(default=None, max_length=20),
    db: AsyncSession = Depends(get_db),
):
    log_service = IncidentLogService(db)

    logs, total = await log_service.get_incident_logs(
        incident_id=incident_id, limit=limit, offset=offset, level=level
    )

    return IncidentLogListResponse(items=logs, total=total, limit=limit, offset=offset)


#  ******************** Incident Events  ******************** #
# Retrieve Incident events
@router.get(
    "/{incident_id}/events",
    response_model=IncidentEventListResponse,
    status_code=status.HTTP_200_OK,
)
async def get_incident_events(
    incident_id: UUID,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    event_type: str = Query(default=None, max_length=50),
    db: AsyncSession = Depends(get_db),
):
    incident_service = IncidentEventService(db)

    events, total = await incident_service.get_incident_events(
        incident_id=incident_id, limit=limit, offset=offset, event_type=event_type
    )

    return IncidentEventListResponse(
        items=events, total=total, limit=limit, offset=offset
    )
