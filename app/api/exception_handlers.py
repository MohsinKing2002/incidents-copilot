from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.core.exceptions import IncidentNotFoundError, InvalidIncidentTransitionError


def register_exception_handlers(app: FastAPI) -> None:
    # Incident not found exception
    @app.exception_handler(IncidentNotFoundError)
    async def incident_not_found_handler(
        request: Request, exc: IncidentNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content={"detail": str(exc)}
        )

    # Invalid status transition exception
    @app.exception_handler(InvalidIncidentTransitionError)
    async def invalid_incident_transition_handler(
        request: Request, exc: InvalidIncidentTransitionError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT, content={"detail": str(exc)}
        )
