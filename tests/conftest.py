import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import settings
from app.db.dependencies import get_db
from app.main import app


@pytest_asyncio.fixture
async def db_session():
    # Safety guard: never run tests against development DB
    database_url = make_url(settings.TEST_DATABASE_URL)

    if database_url.database != "incident_copilot_test":
        raise RuntimeError("Tests must run against test db('incident_copilot_test')")

    # create an engine for this test
    engine = create_async_engine(
        settings.TEST_DATABASE_URL, echo=False, pool_pre_ping=True
    )

    try:
        async with engine.connect() as connection:
            # start outer transaction
            transaction = await connection.begin()

            # create session bound to the connection
            session = AsyncSession(
                bind=connection,
                expire_on_commit=False,
                join_transaction_mode="create_savepoint",
            )

            try:
                yield session

            finally:
                # close the session and rollback outer transaction
                await session.close()

                if transaction.is_active:
                    await transaction.rollback()

    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def client(db_session):
    # Override DB to use Test DB
    async def override_get_db():
        yield db_session

    # Take a snapshot before override
    original_overrides = app.dependency_overrides.copy()

    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)

    try:
        async with AsyncClient(
            transport=transport, base_url="http://test"
        ) as test_client:
            yield test_client

    finally:
        # Clear dependency overrides
        app.dependency_overrides.clear()

        # Restore original overrides
        app.dependency_overrides.update(original_overrides)
