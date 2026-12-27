import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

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
        print(vars(response))

        assert response.status_code == 401


# ******************** Authentication Tests ******************** #
@pytest.mark.asyncio
class TestAuthentication:
    """User authentication tests"""

    # todo


# ******************** Authorization Tests ******************** #
@pytest.mark.asyncio
class TestAuthorization:
    """User authorization tests"""

    # todo
