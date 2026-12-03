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
from app.services import IncidentService

router = APIRouter(prefix="/incidents", tags=["Incidents"])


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
