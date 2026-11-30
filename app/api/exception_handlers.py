from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.core.exceptions import IncidentNotFoundError


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(IncidentNotFoundError)
    async def incident_not_found_handler(
        request: Request, exc: IncidentNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content={"detail": str(exc)}
        )
