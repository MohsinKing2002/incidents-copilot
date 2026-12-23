from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import UserAlreadyExistsError, UserNotFoundError
from app.core.security import hash_password
from app.models import User
from app.repositories import UserRepository
from app.schemas.user import UserCreate


class UserService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.user_repository = UserRepository(db)

    # create user
    async def create_user(self, user_data: UserCreate) -> User:
        email = str(user_data.email).strip().lower()

        existing_user = await self.user_repository.get_by_email(email)

        if existing_user:
            raise UserAlreadyExistsError(email)

        user = User(
            name=user_data.name.strip(),
            email=email,
            hashed_password=hash_password(user_data.password),
            role="viewer",
        )

        try:
            created_user = await self.user_repository.create(user)

            await self.db.commit()
            await self.db.refresh(created_user)

            return created_user
        except IntegrityError as exc:
            await self.db.rollback()
            raise UserAlreadyExistsError(email) from exc

    # get user by ID
    async def get_user_by_id(self, user_id: UUID) -> User:
        user = await self.user_repository.get_by_id(user_id)

        if not user:
            raise UserNotFoundError(user_id=user_id)

        return user

    # get user by Email
    async def get_user_by_email(self, email: str) -> User:
        email = str(email).strip().lower()
        user = await self.user_repository.get_by_email(email)

        if not user:
            raise UserNotFoundError(email=email)

        return user
