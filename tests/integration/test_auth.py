from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import User

BASE_URL = "/api/v1/auth"


# Helper: Register a user through the API
async def register_user(client, email="test@example.com"):
    return await client.post(
        f"{BASE_URL}/register",
        json={"name": "Test User", "email": email, "password": "StrongPsw@123!"},
    )


# Helper: Login through the API
async def login_user(client, email="test@example.com"):
    return await client.post(
        f"{BASE_URL}/login", data={"username": email, "password": "StrongPsw@123!"}
    )


# Helper: Get authenticated user
async def get_authenticated_user(client, token):
    return await client.get(
        f"{BASE_URL}/me", headers={"Authorization": f"Bearer {token}"}
    )


# Helper: Set user role - RBAC
async def set_user_role(db_session: AsyncSession, email: str, role: str):
    result = await db_session.execute(select(User).where(User.email == email))

    user = result.scalar_one()
    user.role = role

    await db_session.flush()

    return user


# Helper: Create Incident through API
async def create_incident(client, token):
    return await client.post(
        "/api/v1/incidents",
        json={
            "title": "Payment API failure",
            "service_name": "payment-service",
            "environment": "production",
            "severity": "critical",
        },
        headers={"Authorization": f"Bearer {token}"},
    )


# ******************** Registration Tests ******************** #
@pytest.mark.asyncio
class TestUserRegistrationAPI:
    """User registration tests"""

    # Test 1: Successful registration
    async def test_register_user(self, client, db_session: AsyncSession):
        response = await register_user(client)

        assert response.status_code == 201

        data = response.json()

        assert data["name"] == "Test User"
        assert data["email"] == "test@example.com"
        assert data["role"] == "viewer"

        # sensitive fields must not be exposed
        assert "hashed_password" not in data
        assert "password" not in data

        # Verify persisted user
        result = await db_session.execute(
            select(User).where(User.email == "test@example.com")
        )

        user = result.scalar_one()

        assert user.id is not None
        assert user.is_active is True
        assert user.role == "viewer"

        # Password must be hashed
        assert user.hashed_password != "StrongPsw@123!"
        assert user.hashed_password.startswith("$argon2")

    # Test 2: Duplicate email
    async def test_register_duplicate_email(self, client):
        first_response = await register_user(client)
        second_response = await register_user(client)

        assert first_response.status_code == 201
        assert second_response.status_code == 409

    # Test 3: Invalid registration payload
    async def test_register_invalid_payload(self, client):
        response = await client.post(
            f"{BASE_URL}/register",
            json={"name": "abc", "email": "invalid-email", "password": "123"},
        )

        assert response.status_code == 422


# ******************** Login Tests ******************** #
@pytest.mark.asyncio
class TestUserLoginAPI:
    """User login tests"""

    # Test 1: Successful login
    async def test_login_success(self, client):
        registration = await register_user(client)

        assert registration.status_code == 201

        response = await login_user(client)

        assert response.status_code == 200

        data = response.json()

        assert data["access_token"]
        assert data["token_type"] == "bearer"

    # Test 2: Invalid Email
    async def test_login_unknown_email(self, client):

        response = await client.post(
            f"{BASE_URL}/login",
            data={"username": "unknown@test.com", "password": "invalid-password"},
        )

        assert response.status_code == 401

    # Test 3: Invalid password
    async def test_login_invalid_password(self, client):
        registration = await register_user(client)
        assert registration.status_code == 201

        response = await client.post(
            f"{BASE_URL}/login",
            data={"username": "example@test.com", "password": "invalid-password"},
        )

        assert response.status_code == 401

    # Test 4: Inactive user cannot login
    async def test_login_inactive_user(self, client, db_session: AsyncSession):
        registration = await register_user(client)
        assert registration.status_code == 201

        result = await db_session.execute(
            select(User).where(User.email == "test@example.com")
        )

        user = result.scalar_one()
        user.is_active = False

        await db_session.flush()

        response = await login_user(client)

        assert response.status_code == 401


# ******************** Authentication Tests ******************** #
@pytest.mark.asyncio
class TestAuthentication:
    """User authentication tests"""

    # Test 1: Valid access token
    async def test_get_current_user(self, client):
        await register_user(client)

        login_response = await login_user(client)
        token = login_response.json()["access_token"]

        response = await get_authenticated_user(client, token)

        assert response.status_code == 200

        data = response.json()

        assert data["email"] == "test@example.com"
        assert data["role"] == "viewer"

    # Test 2: Missing token
    async def test_missing_token(self, client):
        response = await client.get(f"{BASE_URL}/me")

        assert response.status_code == 401

    # Test 3: Malformed token
    async def test_malformed_token(self, client):
        response = await get_authenticated_user(client, "malformed.token.value")

        assert response.status_code == 401

    # Test 4: Expired token
    async def test_expired_token(self, client):
        # Create a JWT token that is already expired
        expired_at = datetime.now(UTC) - timedelta(minutes=10)

        expired_token = jwt.encode(
            {
                "sub": str(uuid4()),
                "exp": expired_at,
                "iat": expired_at - timedelta(minutes=10),
                "type": "access",
            },
            settings.JWT_SECRET_KEY,
            algorithm=settings.JWT_ALGORITHM,
        )

        response = await get_authenticated_user(client, expired_token)

        assert response.status_code == 401

    # Test 5: Invalid signature
    async def test_invalid_signature(self, client):
        # Create a JWT token with an invalid signature
        invalid_token = jwt.encode(
            {
                "sub": str(uuid4()),
                "exp": datetime.now(UTC) + timedelta(minutes=10),
                "type": "access",
            },
            "secret$invalid_secret_key_long_value",
            algorithm=settings.JWT_ALGORITHM,
        )

        response = await get_authenticated_user(client, invalid_token)

        assert response.status_code == 401

    # Test 6: Nonexistent user
    async def test_nonexistent_user(self, client):

        from app.core.security import create_access_token

        token = create_access_token(str(uuid4()))

        response = await get_authenticated_user(client, token)

        assert response.status_code == 401

    # Test 7: Invalid UUID in subject
    async def test_invalid_uuid_subject(self, client):
        from app.core.security import create_access_token

        # Create a token with an invalid UUID in the subject
        invalid_uuid_token = create_access_token("invalid-uuid")

        response = await get_authenticated_user(client, invalid_uuid_token)

        assert response.status_code == 401

    # Test 8: Inactive User cannot access protected endpoint
    async def test_inactive_user_access(self, client, db_session: AsyncSession):
        registration = await register_user(client)
        assert registration.status_code == 201

        login_response = await login_user(client)
        token = login_response.json()["access_token"]

        # Deactivate the user
        result = await db_session.execute(
            select(User).where(User.email == "test@example.com")
        )

        user = result.scalar_one()
        user.is_active = False

        await db_session.flush()

        response = await get_authenticated_user(client, token)

        assert response.status_code == 401


# ******************** Authorization Tests ******************** #
@pytest.mark.asyncio
class TestAuthorization:
    """User authorization tests"""

    # Test 1: Viewer cannot create incident
    async def test_viewer_cannot_create_incident(self, client):
        await register_user(client)

        login_response = await login_user(client)
        token = login_response.json()["access_token"]

        response = await create_incident(client, token)

        assert response.status_code == 403

    # Test 2: Engineer can create incident
    async def test_engineer_can_create_incident(self, client, db_session: AsyncSession):
        await register_user(client, email="engineer@example.com")

        user = await set_user_role(
            db_session=db_session, email="engineer@example.com", role="engineer"
        )

        login_response = await login_user(client, email=user.email)
        token = login_response.json()["access_token"]

        response = await create_incident(client, token)

        assert response.status_code == 201

    # Test 3: Admin can create incident
    async def test_admin_can_create_incident(self, client, db_session: AsyncSession):
        await register_user(client, email="admin@example.com")

        user = await set_user_role(
            db_session=db_session, email="admin@example.com", role="admin"
        )

        login_response = await login_user(client, email=user.email)
        token = login_response.json()["access_token"]

        response = await create_incident(client, token)

        assert response.status_code == 201

    # Test 4: Viewer can retrieve incident
    async def test_viewer_can_retrieve_incident(self, client, db_session: AsyncSession):
        # create engineer and incident
        await register_user(client, email="engineer@example.com")

        user = await set_user_role(
            db_session=db_session, email="engineer@example.com", role="engineer"
        )

        engineer_login_response = await login_user(client, email=user.email)
        engineer_token = engineer_login_response.json()["access_token"]

        incident_response = await create_incident(client, engineer_token)
        incident_id = incident_response.json()["id"]

        assert incident_response.status_code == 201

        # Create viewer and retrieve incident
        viewer_registration = await register_user(client, email="viewer@example.com")
        assert viewer_registration.status_code == 201

        viewer_login_response = await login_user(client, email="viewer@example.com")
        viewer_token = viewer_login_response.json()["access_token"]

        response = await client.get(
            f"/api/v1/incidents/{incident_id}",
            headers={"Authorization": f"Bearer {viewer_token}"},
        )

        assert response.status_code == 200

    # Test 5: Viewer cannot update incident
    async def test_viewer_cannot_update_incident(
        self, client, db_session: AsyncSession
    ):
        # create engineer and incident
        await register_user(client, email="engineer@example.com")

        user = await set_user_role(
            db_session=db_session, email="engineer@example.com", role="engineer"
        )

        engineer_login_response = await login_user(client, email=user.email)
        engineer_token = engineer_login_response.json()["access_token"]

        incident_response = await create_incident(client, engineer_token)
        incident_id = incident_response.json()["id"]

        assert incident_response.status_code == 201

        # Create viewer and attempt to update incident
        viewer_registration = await register_user(client, email="viewer@example.com")
        assert viewer_registration.status_code == 201

        viewer_login_response = await login_user(client, email="viewer@example.com")
        viewer_token = viewer_login_response.json()["access_token"]

        response = await client.patch(
            f"/api/v1/incidents/{incident_id}",
            headers={"Authorization": f"Bearer {viewer_token}"},
            json={"title": "Updated payment failure"},
        )

        assert response.status_code == 403

    # Test 6: Engineer cannot delete incident
    async def test_engineer_cannot_delete_incident(
        self, client, db_session: AsyncSession
    ):
        # create engineer and incident
        await register_user(client, email="engineer@example.com")

        user = await set_user_role(
            db_session=db_session, email="engineer@example.com", role="engineer"
        )

        engineer_login_response = await login_user(client, email=user.email)
        engineer_token = engineer_login_response.json()["access_token"]

        incident_response = await create_incident(client, engineer_token)
        incident_id = incident_response.json()["id"]

        assert incident_response.status_code == 201

        response = await client.delete(
            f"/api/v1/incidents/{incident_id}",
            headers={"Authorization": f"Bearer {engineer_token}"},
        )

        assert response.status_code == 403

    # Test 7: Admin can delete incident
    async def test_admin_can_delete_incident(self, client, db_session: AsyncSession):
        # create admin and incident
        await register_user(client, email="admin@example.com")

        user = await set_user_role(
            db_session=db_session, email="admin@example.com", role="admin"
        )

        admin_login_response = await login_user(client, email=user.email)
        admin_token = admin_login_response.json()["access_token"]

        incident_response = await create_incident(client, admin_token)
        incident_id = incident_response.json()["id"]

        assert incident_response.status_code == 201

        response = await client.delete(
            f"/api/v1/incidents/{incident_id}",
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 204

    # Test 8: Unauthenticated user cannot access incidents
    async def test_unauthenticated_user_cannot_access_incidents(self, client):

        response = await client.get("/api/v1/incidents")

        assert response.status_code == 401

    # Test 9: Engineer can transition incident status
    async def test_engineer_can_transition_incident_status(
        self, client, db_session: AsyncSession
    ):
        # create engineer and incident
        await register_user(client, email="engineer@example.com")

        user = await set_user_role(
            db_session=db_session, email="engineer@example.com", role="engineer"
        )

        engineer_login_response = await login_user(client, email=user.email)
        engineer_token = engineer_login_response.json()["access_token"]

        incident_response = await create_incident(client, engineer_token)
        incident_id = incident_response.json()["id"]

        assert incident_response.status_code == 201

        response = await client.patch(
            f"/api/v1/incidents/{incident_id}/status",
            headers={"Authorization": f"Bearer {engineer_token}"},
            json={"status": "acknowledged"},
        )

        assert response.status_code == 200
