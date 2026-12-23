from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User


class UserRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    # Create User
    async def create(self, user: User) -> User:
        self.db.add(user)

        await self.db.flush()

        return user

    # Get User by ID
    async def get_by_id(self, user_id: UUID) -> User | None:
        return await self.db.get(User, user_id)

    # Get User by Email
    async def get_by_email(self, email: str) -> User | None:
        query = select(User).where(User.email == email)

        result = await self.db.execute(query)
        return result.scalar_one_or_none()
