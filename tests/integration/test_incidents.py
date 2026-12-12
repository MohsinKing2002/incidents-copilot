import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import IncidentNotFoundError, InvalidIncidentTransitionError
from app.models import Incident, IncidentEvent, IncidentLog
from app.repositories import IncidentEventRepository
from app.schemas.incident import IncidentCreate, IncidentUpdate
from app.schemas.incident_log import IncidentLogCreate
from app.services import IncidentEventService, IncidentLogService, IncidentService


#  ******************** DB Connection  ******************** #
@pytest.mark.asyncio
class TestDatabase:
    """Database connection tests"""

    # Note: 'self' is required as the first argument inside classes
    # Test database connection
    async def test_database_connection(self, db_session: AsyncSession):
        result = await db_session.execute(text("SELECT 1"))
        assert result.scalar_one() == 1


#  ******************** Integration Tests: Incidents  ******************** #
@pytest.mark.asyncio
class TestIncidents:
    """Incident tests with CRUDs, logs and lifecycle events"""

    # Test creating an incident and inital lifecycle event
    async def test_create_incident(self, db_session: AsyncSession):

        incident_service = IncidentService(db_session)

        data = IncidentCreate(
            title="Payment service unavailable",
            description="Payment API returning 503 errors",
            service_name="payment-service",
            environment="production",
            severity="critical",
        )
        saved_incident = await incident_service.create_incident(
            data=data, actor="mohsin@example.com"
        )

        # Verify Incident
        assert saved_incident.id is not None
        assert saved_incident.title == "Payment service unavailable"
        assert saved_incident.severity == "critical"
        assert saved_incident.status == "open"
        assert saved_incident.created_at is not None

        # Verify initial event
        result = await db_session.execute(
            select(IncidentEvent).where(IncidentEvent.incident_id == saved_incident.id)
        )

        event = result.scalar_one()

        assert event.event_type == "incident_created"
        assert event.old_value is None
        assert event.new_value == "open"
        assert event.actor == "mohsin@example.com"

    # Test create incident rollback
    async def test_create_incident_rollback(
        self, db_session: AsyncSession, monkeypatch
    ):
        async def failing_create(self, event):
            raise RuntimeError("Simulated event creation failure")

        monkeypatch.setattr(IncidentEventRepository, "create", failing_create)

        incident_service = IncidentService(db_session)

        data = IncidentCreate(
            title="Payment service unavailable",
            description="Payment API returning 503 errors",
            service_name="payment-service",
            environment="production",
            severity="critical",
        )

        with pytest.raises(RuntimeError, match="Simulated event creation failure"):
            await incident_service.create_incident(data=data)

        # Verify incident was rolled back
        result = await db_session.execute(
            select(Incident).where(Incident.title == "Payment service unavailable")
        )

        assert result.scalar_one_or_none() is None

        # Verify event was not persisted
        result = await db_session.execute(select(IncidentEvent))

        assert result.scalars().all() == []

    # Test creating multiple incident logs
    async def test_create_multiple_incident_logs(self, db_session: AsyncSession):
        # 1. Create an incident
        incident = Incident(
            title="Payment service unavailable",
            service_name="payment-service",
            environment="production",
            severity="critical",
        )

        # 2. Create multiple logs
        log1 = IncidentLog(
            message="Payment API returned 503",
            source="api-gateway",
            level="ERROR",
        )

        log2 = IncidentLog(
            message="Database connection timeout",
            source="payment-service",
            level="ERROR",
        )

        log3 = IncidentLog(
            message="Connection pool exhausted",
            source="payment-service",
            level="CRITICAL",
        )

        # 3. associates log with the incident
        incident.logs.extend([log1, log2, log3])

        # 4. Persist everything
        db_session.add(incident)
        await db_session.commit()

        # 5. Verify foreign key relationships
        assert log1.incident_id == incident.id
        assert log2.incident_id == incident.id
        assert log3.incident_id == incident.id

        # 6. retrieve incident with logs
        result = await db_session.execute(
            select(Incident)
            .options(selectinload(Incident.logs))
            .where(Incident.id == incident.id)
        )

        saved_incident = result.scalar_one()

        # 7. verify persisted relationships
        assert len(saved_incident.logs) == 3
        assert {log.message for log in saved_incident.logs} == {
            "Payment API returned 503",
            "Database connection timeout",
            "Connection pool exhausted",
        }

    # Test creating multiple incident events
    async def test_create_multiple_incident_event(self, db_session: AsyncSession):
        # 1. Create an incident
        incident = Incident(
            title="Payment service outage",
            service_name="payment-service",
            environment="production",
            severity="critical",
        )

        db_session.add(incident)
        await db_session.flush()  # Flush to get the incident ID before creating events

        # 2. Create lifecycle events
        events = [
            IncidentEvent(
                incident_id=incident.id,
                event_type="status_changed",
                old_value=None,
                new_value="open",
                details="Incident created",
                actor="system",
            ),
            IncidentEvent(
                incident_id=incident.id,
                event_type="status_changed",
                old_value="open",
                new_value="investigating",
                details="Engineer started investigation",
                actor="engineer@example.com",
            ),
            IncidentEvent(
                incident_id=incident.id,
                event_type="status_changed",
                old_value="investigating",
                new_value="resolved",
                details="Database connection issue fixed",
                actor="engineer@example.com",
            ),
        ]

        # 3. associates events with the incident
        db_session.add_all(events)
        await db_session.commit()

        # 4. retrieve incident with events
        result = await db_session.execute(
            select(Incident)
            .options(selectinload(Incident.events))
            .where(Incident.id == incident.id)
        )

        saved_incident = result.scalar_one()

        # 5. verify
        assert len(saved_incident.events) == 3

        assert saved_incident.events[0].old_value is None
        assert saved_incident.events[1].new_value == "investigating"
        assert saved_incident.events[2].new_value == "resolved"

        assert all(event.incident_id == incident.id for event in saved_incident.events)

    # Test handling of invalid incident foreign key
    async def test_invalid_incident_foreign_key(self, db_session: AsyncSession):
        # Generate a random UUID that doesn't exist in the database
        invalid_incident_id = uuid.uuid4()

        # Attempt to create a log for the invalid incident
        invalid_log = IncidentLog(
            incident_id=invalid_incident_id,
            message="This log references a non-existent incident",
            source="payment-service",
            level="ERROR",
        )

        db_session.add(invalid_log)

        with pytest.raises(IntegrityError):
            await db_session.flush()

        # recover the session after failed flush
        await db_session.rollback()

    # Test invalid incident fields (3 tests)
    @pytest.mark.parametrize(
        ("field", "invalid_value"),
        [
            ("environment", "invalid-env"),
            ("severity", "invalid-severity"),
            ("status", "invalid-status"),
        ],
    )
    async def test_invalid_incident_check_constraints(
        self, db_session: AsyncSession, field: str, invalid_value: str
    ):
        incident_data = {
            "title": "Invalid incident",
            "service_name": "payment-service",
            "environment": "production",
            "severity": "high",
            "status": "open",
        }

        # override one field with invalid value
        incident_data[field] = invalid_value

        incident = Incident(**incident_data)

        db_session.add(incident)

        with pytest.raises(IntegrityError):
            await db_session.flush()

        await db_session.rollback()

    # Test cascading delete of child records
    async def test_cascade_delete_incident(self, db_session: AsyncSession):
        # 1. create parent incident
        incident = Incident(
            title="Payment service outage",
            service_name="payment-service",
            environment="production",
            severity="critical",
        )

        db_session.add(incident)
        await (
            db_session.flush()
        )  # Flush to get the incident ID before creating logs/events

        # 2. create child records using foreign key
        logs = [
            IncidentLog(
                incident_id=incident.id,
                message=f"Error log {i}",
                source="payment-service",
                level="ERROR",
            )
            for i in range(3)
        ]

        events = [
            IncidentEvent(
                incident_id=incident.id,
                event_type="status_changed",
                old_value="open",
                new_value="investigating",
                actor="engineer@example.com",
            ),
            IncidentEvent(
                incident_id=incident.id,
                event_type="status_changed",
                old_value="investigating",
                new_value="resolved",
                actor="engineer@example.com",
            ),
        ]

        db_session.add_all(logs + events)
        await db_session.commit()

        # 3. delete parent incident
        await db_session.delete(incident)
        await db_session.commit()

        # 4. verify parent deletion
        result = await db_session.execute(
            select(Incident).where(Incident.id == incident.id)
        )

        assert result.scalar_one_or_none() is None

        # 5. verify child records are also deleted
        logs_count = await db_session.scalar(
            select(func.count())
            .select_from(IncidentLog)
            .where(IncidentLog.incident_id == incident.id)
        )

        events_count = await db_session.scalar(
            select(func.count())
            .select_from(IncidentEvent)
            .where(IncidentEvent.incident_id == incident.id)
        )

        assert logs_count == 0
        assert events_count == 0

    # Test transaction rollback
    async def test_transaction_rollback(self, db_session: AsyncSession):
        # 1. create indicent
        incident = Incident(
            title="Temporary outage",
            service_name="payment-service",
            environment="production",
            severity="high",
        )

        db_session.add(incident)

        # 2. Flush insert to PostgreSQL
        await db_session.flush()

        incident_id = incident.id

        # 3. incident existance verify
        result = await db_session.execute(
            select(Incident).where(Incident.id == incident_id)
        )

        assert result.scalar_one_or_none() is not None

        # 4. rollback the session transaction
        await db_session.rollback()

        # 5. verify incident - no longer exists
        result = await db_session.execute(
            select(Incident).where(Incident.id == incident_id)
        )

        assert result.scalar_one_or_none() is None

    # Test Incident retrieval by ID

    async def test_get_incident_by_id(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)

        # 1. Create an incident
        data = IncidentCreate(
            title="Payment service unavailable",
            description="Payment API returning 503 errors",
            service_name="payment-service",
            environment="production",
            severity="critical",
        )

        created_incident = await incident_service.create_incident(data=data)

        # 2. Retrieve the incident
        retrieved_incident = await incident_service.get_incident_by_id(
            created_incident.id
        )

        # 3. Verify
        assert retrieved_incident is not None
        assert retrieved_incident.id == created_incident.id
        assert retrieved_incident.title == "Payment service unavailable"
        assert retrieved_incident.status == "open"

    # Test Non-existance Incident Retrieval

    async def test_get_non_existing_incident(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)

        invalid_inc_id = uuid.uuid4()

        with pytest.raises(IncidentNotFoundError) as exc_info:
            await incident_service.get_incident_by_id(invalid_inc_id)

        assert exc_info.value.incident_id == invalid_inc_id

    # Test retrieve all incidents with pagination
    async def test_get_all_incidents_with_pagination(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)

        # 1. Create three incidents
        for i in range(3):
            data = IncidentCreate(
                title=f"Incident {i + 1}",
                description=f"Description {i + 1}",
                service_name="payment-service",
                environment="production",
                severity="high",
            )

            await incident_service.create_incident(data=data)

        # 2. Retrieve first and second page
        first_page, first_total = await incident_service.get_all_incidents(
            limit=2, offset=0
        )
        second_page, second_total = await incident_service.get_all_incidents(
            limit=2, offset=2
        )

        # 3. Verify first and second page
        assert len(first_page) == 2
        assert first_total == 3

        assert len(second_page) == 1
        assert second_total == 3

        # 4. Verify no-duplicate id between first & second page
        first_page_ids = {incident.id for incident in first_page}
        second_page_ids = {incident.id for incident in second_page}

        assert first_page_ids.isdisjoint(second_page_ids)

        # 5. Verify all records are retrieved
        assert len(first_page_ids | second_page_ids) == 3

    # Test Incident update
    # Test 1: Partial update preserves other fields
    async def test_update_incident(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)
        incident = IncidentCreate(
            title="Payment failure",
            description="Payment API returning errors",
            service_name="payment-service",
            environment="production",
            severity="critical",
        )

        created_incident = await incident_service.create_incident(incident)

        update_data = IncidentUpdate(
            severity="high", description="Intermittent payment failures"
        )

        updated_incident = await incident_service.update_incident(
            created_incident.id, update_data, actor="test@example.com"
        )

        assert updated_incident.id == created_incident.id
        assert updated_incident.severity == "high"
        assert updated_incident.description == "Intermittent payment failures"

        # Unspecified fields must remain unchanged.
        assert updated_incident.title == "Payment failure"
        assert updated_incident.service_name == "payment-service"
        assert updated_incident.environment == "production"
        assert updated_incident.status == "open"

    # Test 2: Clear a nullable field
    async def test_update_incident_clear_description(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)
        incident = IncidentCreate(
            title="Payment failure",
            description="initial description",
            service_name="payment-service",
            environment="production",
            severity="critical",
        )

        created_incident = await incident_service.create_incident(incident)
        updated_incident = await incident_service.update_incident(
            created_incident.id, IncidentUpdate(description=None)
        )

        assert updated_incident.description is None

    # Test 3: Non-existing incident
    async def test_update_non_existing_incident(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)

        invalid_incident_id = uuid.uuid4()

        with pytest.raises(IncidentNotFoundError):
            await incident_service.update_incident(
                incident_id=invalid_incident_id, data=IncidentUpdate(severity="high")
            )

    # Test Incident Deletion
    # Test 1: successful deleton
    async def test_delete_incident(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)
        incident = IncidentCreate(
            title="Payment failure",
            service_name="payment-service",
            environment="production",
            severity="critical",
        )

        created_incident = await incident_service.create_incident(incident)

        await incident_service.delete_incident(created_incident.id)

        with pytest.raises(IncidentNotFoundError):
            await incident_service.get_incident_by_id(created_incident.id)

    # Test 2: Cannot delete a non-existing incident
    async def test_delete_non_existing_incident(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)
        invalid_incident_id = uuid.uuid4()

        with pytest.raises(IncidentNotFoundError):
            await incident_service.delete_incident(invalid_incident_id)

    # Test 3: Audit event is preserved
    async def test_delete_incident_events_preserved(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)
        event_repository = IncidentEventRepository(db_session)

        incident = IncidentCreate(
            title="Payment failure",
            service_name="payment-service",
            environment="production",
            severity="critical",
        )
        created_incident = await incident_service.create_incident(incident)
        await incident_service.delete_incident(created_incident.id)

        # retrieve events
        events, _ = await event_repository.get_events_by_incident(
            incident_id=created_incident.id,
            limit=10,
            offset=0,
        )

        # verify event is preserved
        assert any(
            event.incident_id == created_incident.id
            and event.event_type == "incident_deleted"
            for event in events
        )

    # Test 4: Deleted incidents are excluded from listing
    async def test_delete_incident_exclude_from_listing(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)
        incident1 = IncidentCreate(
            title="Payment failure",
            service_name="payment-service",
            environment="production",
            severity="critical",
        )
        incident2 = IncidentCreate(
            title="Payment failure",
            service_name="payment-service",
            environment="production",
            severity="critical",
        )

        created_incident1 = await incident_service.create_incident(incident1)
        created_incident2 = await incident_service.create_incident(incident2)

        await incident_service.delete_incident(created_incident1.id)

        rem_incidents, total = await incident_service.get_all_incidents(
            limit=10, offset=0
        )

        assert total == 1
        assert len(rem_incidents) == 1
        assert rem_incidents[0].id == created_incident2.id


#  ******************** Integration Test: Incident Logs  ******************** #
@pytest.mark.asyncio
class TestIncidentLogs:
    """Incident Log tests"""

    # Test 1: succesfull log created
    async def test_create_incident_log(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)
        log_service = IncidentLogService(db_session)

        # Incident creation
        incident = await incident_service.create_incident(
            IncidentCreate(
                title="Payment API failure",
                service_name="payment-service",
                environment="production",
                severity="critical",
            )
        )

        # Log creation
        log = await log_service.create_log(
            incident_id=incident.id,
            data=IncidentLogCreate(
                message="Database connection timeout",
                source="payment-service",
                level="ERROR",
            ),
        )

        # Verify
        assert log.incident_id is not None
        assert log.incident_id == incident.id
        assert log.message == "Database connection timeout"
        assert log.level == "ERROR"
        assert log.created_at is not None

    # Test 2: Optional field omitted
    async def test_create_incident_log_optional_fields(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)
        log_service = IncidentLogService(db_session)

        # Incident creation
        incident = await incident_service.create_incident(
            IncidentCreate(
                title="Payment API failure",
                service_name="payment-service",
                environment="production",
                severity="critical",
            )
        )

        # Log creation
        log = await log_service.create_log(
            incident_id=incident.id,
            data=IncidentLogCreate(
                message="Database connection timeout",
            ),
        )

        # Verify
        assert log.incident_id == incident.id
        assert log.message == "Database connection timeout"
        assert log.source is None
        assert log.level is None
        assert log.logged_at is None
        assert log.created_at is not None

    # Test 3: Log creation for non-existent incident
    async def test_create_log_for_nonexistent_incident(self, db_session: AsyncSession):
        log_service = IncidentLogService(db_session)

        # Log creation
        with pytest.raises(IncidentNotFoundError):
            await log_service.create_log(
                incident_id=uuid.uuid4(),
                data=IncidentLogCreate(message="Database connection timeout"),
            )

    # Test 4: succesfull log retrieval
    async def test_get_incident_logs(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)
        log_service = IncidentLogService(db_session)

        # Incident creation
        incident = await incident_service.create_incident(
            IncidentCreate(
                title="Payment API failure",
                service_name="payment-service",
                environment="production",
                severity="critical",
            )
        )

        # Log creation
        for i in range(3):
            await log_service.create_log(
                incident_id=incident.id,
                data=IncidentLogCreate(
                    message=f"Application log - {i}",
                    source=f"Source - {i}",
                ),
            )

        logs, total = await log_service.get_incident_logs(incident_id=incident.id)

        # Verify
        assert total == 3
        assert len(logs) == 3
        assert all(log.incident_id == incident.id for log in logs)

    # Test 5: Empty log collection
    async def test_get_incident_logs_empty(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)
        log_service = IncidentLogService(db_session)

        # Incident creation
        incident = await incident_service.create_incident(
            IncidentCreate(
                title="Payment API failure",
                service_name="payment-service",
                environment="production",
                severity="critical",
            )
        )

        logs, total = await log_service.get_incident_logs(incident_id=incident.id)

        # Verify
        assert logs == []
        assert total == 0

    # Test 6: Pagination
    async def test_get_incident_logs_pagination(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)
        log_service = IncidentLogService(db_session)

        # Incident creation
        incident = await incident_service.create_incident(
            IncidentCreate(
                title="Payment API failure",
                service_name="payment-service",
                environment="production",
                severity="critical",
            )
        )

        # Logs creation
        for i in range(5):
            await log_service.create_log(
                incident_id=incident.id,
                data=IncidentLogCreate(
                    message=f"Logs {i}",
                    logged_at=datetime.now(UTC) + timedelta(seconds=i),
                ),
            )

        logs, total = await log_service.get_incident_logs(
            incident_id=incident.id, limit=2, offset=2
        )

        # Verify
        assert total == 5
        assert len(logs) == 2

    # Test 7: Log-level filtering
    async def test_get_incident_logs_filter_by_level(
        self,
        db_session: AsyncSession,
    ):

        incident_service = IncidentService(db_session)
        log_service = IncidentLogService(db_session)

        incident = await incident_service.create_incident(
            IncidentCreate(
                title="Payment failure",
                service_name="payment-service",
                environment="production",
                severity="critical",
            )
        )

        for level in ["ERROR", "INFO", "ERROR", "WARNING"]:
            await log_service.create_log(
                incident_id=incident.id,
                data=IncidentLogCreate(
                    message=f"Log with level {level}",
                    level=level,
                ),
            )

        logs, total = await log_service.get_incident_logs(
            incident_id=incident.id, limit=10, offset=0, level="ERROR"
        )

        assert total == 2
        assert len(logs) == 2
        assert all(log.level == "ERROR" for log in logs)

    # Test 8: Retrieval for non-existent incident
    async def test_get_logs_for_nonexistent_incident(
        self,
        db_session: AsyncSession,
    ):

        log_service = IncidentLogService(db_session)

        with pytest.raises(IncidentNotFoundError):
            await log_service.get_incident_logs(incident_id=uuid.uuid4())

    # Test 9: Soft-deleted incident cannot retrieve logs, but logs remain preserved
    async def test_soft_delete_preserves_incident_logs(
        self,
        db_session: AsyncSession,
    ):

        incident_service = IncidentService(db_session)
        log_service = IncidentLogService(db_session)

        incident = await incident_service.create_incident(
            IncidentCreate(
                title="Payment failure",
                service_name="payment-service",
                environment="production",
                severity="critical",
            )
        )

        await log_service.create_log(
            incident_id=incident.id,
            data=IncidentLogCreate(
                message="Payment database timeout",
                level="ERROR",
            ),
        )

        # delete incident
        await incident_service.delete_incident(incident_id=incident.id)

        # Normal log retrieval - should reject
        with pytest.raises(IncidentNotFoundError):
            await log_service.get_incident_logs(incident_id=incident.id)

        # But historical logs must remain in the database
        result = await db_session.execute(
            select(IncidentLog).where(IncidentLog.incident_id == incident.id)
        )

        logs = result.scalars().all()

        assert len(logs) == 1
        assert logs[0].message == "Payment database timeout"
        assert logs[0].level == "ERROR"

    # Test 10: Verify chronological ordering
    async def test_get_incident_logs_chronological_order(
        self,
        db_session: AsyncSession,
    ):

        incident_service = IncidentService(db_session)
        log_service = IncidentLogService(db_session)

        incident = await incident_service.create_incident(
            IncidentCreate(
                title="Payment failure",
                service_name="payment-service",
                environment="production",
                severity="critical",
            )
        )

        timestamps = [
            datetime(2026, 12, 7, 0, tzinfo=UTC),
            datetime(2026, 12, 8, 0, tzinfo=UTC),
            datetime(2026, 12, 9, 0, tzinfo=UTC),
            datetime(2026, 12, 10, 0, tzinfo=UTC),
        ]

        for i, timestamp in enumerate(timestamps):
            await log_service.create_log(
                incident_id=incident.id,
                data=IncidentLogCreate(message=f"Log {i}", logged_at=timestamp),
            )

        logs, total = await log_service.get_incident_logs(incident_id=incident.id)

        assert total == 4
        assert [log.logged_at for log in logs] == list(reversed(timestamps))


#  ******************** Integration Test: Incident Logs  ******************** #
@pytest.mark.asyncio
class TestIncidentEvents:
    """Incident Event tests"""

    # Test 1: succesfull event retrieval
    async def test_get_incident_events(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)
        event_service = IncidentEventService(db_session)

        # Incident creation
        incident = await incident_service.create_incident(
            IncidentCreate(
                title="Payment API failure",
                service_name="payment-service",
                environment="production",
                severity="critical",
            )
        )

        events, total = await event_service.get_incident_events(incident_id=incident.id)

        assert total == 1
        assert len(events) == 1
        assert events[0].incident_id == incident.id
        assert events[0].event_type == "incident_created"
        assert events[0].new_value == "open"

    # Test 2: succesfull event retrieval - pagination
    async def test_get_incident_events_pagination(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)
        event_service = IncidentEventService(db_session)

        # Incident creation and update (event lifecycle)
        incident = await incident_service.create_incident(
            IncidentCreate(
                title="Payment API failure",
                service_name="payment-service",
                environment="production",
                severity="critical",
            )
        )
        await incident_service.update_incident(
            incident_id=incident.id,
            data=IncidentUpdate(title="Payment service unavailable"),
        )

        events, total = await event_service.get_incident_events(
            incident_id=incident.id, limit=1, offset=0
        )

        assert total == 2
        assert len(events) == 1

        next_events, next_total = await event_service.get_incident_events(
            incident_id=incident.id, limit=1, offset=1
        )

        assert next_total == 2
        assert len(next_events) == 1
        assert events[0].id != next_events[0].id

    # Test 3: filter events by event_type
    async def test_get_incident_events_filter_by_type(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)
        event_service = IncidentEventService(db_session)

        # Incident creation
        incident = await incident_service.create_incident(
            IncidentCreate(
                title="Payment API failure",
                service_name="payment-service",
                environment="production",
                severity="critical",
            )
        )

        await incident_service.update_incident(
            incident_id=incident.id,
            data=IncidentUpdate(
                title="Payment service unavailable",
                severity="high",
            ),
        )

        events, total = await event_service.get_incident_events(
            incident_id=incident.id, event_type="incident_updated"
        )

        assert total == 2
        assert len(events) == 2
        assert all(event.event_type == "incident_updated" for event in events)

    # Test 4: non-existent incident
    async def test_get_events_for_nonexistent_incident(self, db_session: AsyncSession):
        event_service = IncidentEventService(db_session)

        with pytest.raises(IncidentNotFoundError):
            await event_service.get_incident_events(uuid.uuid4())

    # Test 5: soft-deleted incident
    async def test_get_events_for_soft_deleted_incident(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)
        event_service = IncidentEventService(db_session)

        # Incident creation
        incident = await incident_service.create_incident(
            IncidentCreate(
                title="Payment API failure",
                service_name="payment-service",
                environment="production",
                severity="critical",
            )
        )

        # soft-delete incident
        await incident_service.delete_incident(incident.id)

        with pytest.raises(IncidentNotFoundError):
            await event_service.get_incident_events(incident.id)

        # Verify audit history is preserved
        result = await db_session.execute(
            select(IncidentEvent).where(IncidentEvent.incident_id == incident.id)
        )

        events = result.scalars().all()

        assert len(events) == 2
        assert {event.event_type for event in events} == {
            "incident_created",
            "incident_deleted",
        }


#  ******************** Integration Tests: Inc Status Transition ******************** #
@pytest.mark.asyncio
class TestIncidentStatusTransition:
    """Incident Status transition tests"""

    # Test 1: Successful lifecycle transitions
    async def test_incident_lifecycle_transitions(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)

        incident = await incident_service.create_incident(
            IncidentCreate(
                title="Payment failure",
                service_name="payment-service",
                environment="production",
                severity="critical",
            )
        )

        transitions = [
            "acknowledged",
            "investigating",
            "resolved",
            "closed",
        ]

        # Status updates
        for requested_status in transitions:
            incident = await incident_service.transition_status(
                incident_id=incident.id, requested_status=requested_status
            )

            # Verify status transition
            assert incident.status == requested_status

        # Verify resolved timestamp
        assert incident.resolved_at is not None

    # Test 2: Reopen a resolved incident
    async def test_reopen_resolved_incident(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)

        incident = await incident_service.create_incident(
            IncidentCreate(
                title="Payment failure",
                service_name="payment-service",
                environment="production",
                severity="critical",
            )
        )

        transitions = [
            "acknowledged",
            "investigating",
            "resolved",
        ]

        # Status updates
        for requested_status in transitions:
            incident = await incident_service.transition_status(
                incident_id=incident.id, requested_status=requested_status
            )

            # Verify status transition
            assert incident.status == requested_status

        assert incident.resolved_at is not None

        # re-open from resolved to investigating and <=> then Verify
        incident = await incident_service.transition_status(
            incident_id=incident.id, requested_status=transitions[1]
        )

        assert incident.status == transitions[1]
        assert incident.resolved_at is None

    # Test 3: Invalid Transition
    async def test_invalid_incident_transitions(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)

        incident = await incident_service.create_incident(
            IncidentCreate(
                title="Payment failure",
                service_name="payment-service",
                environment="production",
                severity="critical",
            )
        )

        # Invalid Status updates
        with pytest.raises(InvalidIncidentTransitionError):
            await incident_service.transition_status(
                incident_id=incident.id, requested_status="resolved"
            )

    # Test 4: Closed incident cannot transition
    async def test_closed_incident_cannot_transition(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)

        incident = await incident_service.create_incident(
            IncidentCreate(
                title="Payment failure",
                service_name="payment-service",
                environment="production",
                severity="critical",
            )
        )

        transitions = ["acknowledged", "investigating", "resolved", "closed"]

        # Status updates
        for requested_status in transitions:
            incident = await incident_service.transition_status(
                incident_id=incident.id, requested_status=requested_status
            )

            # Verify status transition
            assert incident.status == requested_status

        # Status update for Closed Inc
        with pytest.raises(InvalidIncidentTransitionError):
            await incident_service.transition_status(
                incident_id=incident.id, requested_status=transitions[2]
            )

    # Test 5: Non-existent Incident
    async def test_transition_nonexistent_incident(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)

        # Status update for Closed Inc
        with pytest.raises(IncidentNotFoundError):
            await incident_service.transition_status(
                incident_id=uuid.uuid4(), requested_status="acknowledged"
            )

    # Test 6: Soft-deleted Incident
    async def test_transition_soft_deleted_incident(self, db_session: AsyncSession):
        incident_service = IncidentService(db_session)

        incident = await incident_service.create_incident(
            IncidentCreate(
                title="Payment failure",
                service_name="payment-service",
                environment="production",
                severity="critical",
            )
        )

        # delete incident
        await incident_service.delete_incident(incident.id)

        with pytest.raises(IncidentNotFoundError):
            await incident_service.transition_status(
                incident_id=incident.id, requested_status="acknowledged"
            )

    # Test 7: Successful lifecycle transitions
    async def test_incident_lifecycle_transitions_audit_events(
        self, db_session: AsyncSession
    ):
        incident_service = IncidentService(db_session)
        event_service = IncidentEventService(db_session)

        incident = await incident_service.create_incident(
            IncidentCreate(
                title="Payment failure",
                service_name="payment-service",
                environment="production",
                severity="critical",
            )
        )

        transitions = ["acknowledged", "investigating"]

        # Status updates
        for requested_status in transitions:
            incident = await incident_service.transition_status(
                incident_id=incident.id, requested_status=requested_status
            )

            # Verify status transition
            assert incident.status == requested_status

        events, total = await event_service.get_incident_events(
            incident_id=incident.id, event_type="incident_status_changed"
        )

        # Verify :: Events are in newest first order
        assert total == 2

        assert events[0].old_value == transitions[0]
        assert events[0].new_value == transitions[1]

        assert events[1].old_value == "open"
        assert events[1].new_value == transitions[0]
