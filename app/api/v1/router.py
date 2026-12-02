from fastapi import APIRouter

from app.api.v1.routes import health, incident

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(incident.router)
api_router.include_router(health.router)
