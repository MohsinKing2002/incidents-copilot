from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.exception_handlers import register_exception_handlers
from app.api.v1.router import api_router
from app.db.session import engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield

    await engine.dispose()


app = FastAPI(
    title="AI Incident Management Copilot",
    description="AI-powered incident investigation and management platform",
    version="0.1.0",
    lifespan=lifespan,
)

# exception handler
register_exception_handlers(app)


@app.get("/")
async def root():
    return {"message": "Welcome to the AI Incident Management Copilot"}


# include api routers
app.include_router(api_router)
