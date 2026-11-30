from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.dependencies import get_db
from app.schemas.incident import IncidentCreate, IncidentResponse
from app.services import IncidentService

router = APIRouter(prefix="/incidents", tags=["Incidents"])


@router.post("", response_model=IncidentResponse, status_code=status.HTTP_201_CREATED)
async def create_incident(data: IncidentCreate, db: AsyncSession = Depends(get_db)):
    incident_service = IncidentService(db)

    incident = await incident_service.create_incident(data=data)

    return incident


@router.get(
    "/{incident_id}",
    response_model=IncidentResponse,
    status_code=status.HTTP_200_OK,
)
async def get_incident_by_id(incident_id: UUID, db: AsyncSession = Depends(get_db)):
    incident_service = IncidentService(db)

    incident = await incident_service.get_incident_by_id(incident_id)

    return incident
