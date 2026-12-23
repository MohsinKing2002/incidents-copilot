from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import UserAlreadyExistsError, UserNotFoundError
from app.core.security import verify_password
from app.schemas.user import UserCreate
from app.services import UserService


#  ******************** Integration Tests: User Registration  ******************** #
@pytest.mark.asyncio
class TestUserRegistration:
    """User registration integration tests."""

    # 1. successful registration
    async def test_user_create(self, db_session: AsyncSession):
        user_service = UserService(db_session)

        user = await user_service.create_user(
            UserCreate(
                name="Test User", email="test@example.com", password="testPwd@123"
            )
        )

        assert user.id is not None
        assert user.created_at is not None
        assert user.email == "test@example.com"
        assert user.role == "viewer"
        assert user.is_active == True
        assert user.hashed_password != "testPwd@123"

    # 2. password hashing and verification
    async def test_user_password_hashing(self, db_session: AsyncSession):
        user_service = UserService(db_session)
        password = "StrongPassword@123"

        user = await user_service.create_user(
            UserCreate(name="Test User", email="test@example.com", password=password)
        )

        assert verify_password(password, user.hashed_password) is True
        assert verify_password("WrongPassword@321", user.hashed_password) is False

    # 3. email normalization
    async def test_user_email_normalization(self, db_session: AsyncSession):
        user_service = UserService(db_session)

        user = await user_service.create_user(
            UserCreate(
                name="Test User", email="TEST@EXAMPLE.COM", password="testPwd@123"
            )
        )

        assert user.email == "test@example.com"

    # 4. Duplicate email
    async def test_user_duplicate_email(self, db_session: AsyncSession):
        user_service = UserService(db_session)

        await user_service.create_user(
            UserCreate(
                name="Test User", email="test@example.com", password="testPwd@123"
            )
        )

        with pytest.raises(UserAlreadyExistsError):
            await user_service.create_user(
                UserCreate(
                    name="Test User 2",
                    email="test@example.com",
                    password="testPwd@1234",
                )
            )


#  ******************** Integration Tests: User Retrieval  ******************** #
@pytest.mark.asyncio
class TestUserRetrieval:
    """User retrieval integration tests."""

    # 1. Get user by ID
    async def test_get_user_by_id(self, db_session: AsyncSession):
        user_service = UserService(db_session)

        # Create a user
        user = await user_service.create_user(
            UserCreate(
                name="Test User", email="test@example.com", password="testPwd@123"
            )
        )

        # Retrieve the user by ID
        retrieved_user = await user_service.get_user_by_id(user.id)

        assert retrieved_user.id == user.id
        assert retrieved_user.email == user.email

    # 2. Get user by Email
    async def test_get_user_by_email(self, db_session: AsyncSession):
        user_service = UserService(db_session)

        # Create a user
        user = await user_service.create_user(
            UserCreate(
                name="Test User", email="test@example.com", password="testPwd@123"
            )
        )

        # Retrieve the user by Email
        retrieved_user = await user_service.get_user_by_email("TEST@EXAMPLE.COM")

        assert retrieved_user.id == user.id
        assert retrieved_user.email == user.email

    # 3. Get user by Invalid ID
    async def test_get_user_by_invalid_id(self, db_session: AsyncSession):
        user_service = UserService(db_session)

        with pytest.raises(UserNotFoundError):
            await user_service.get_user_by_id(uuid4())

    # 4. Get user by Invalid Email
    async def test_get_user_by_invalid_email(self, db_session: AsyncSession):
        user_service = UserService(db_session)

        with pytest.raises(UserNotFoundError):
            await user_service.get_user_by_email("invalid@example.com")
