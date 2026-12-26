from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import InvalidCredentialsError, UserNotFoundError
from app.core.security import create_access_token, verify_password
from app.schemas.user import TokenResponse, UserCreate
from app.services.user_service import UserService


class AuthService:
    def __init__(self, db: AsyncSession):
        self.user_service = UserService(db)

    # Register a user
    async def register(self, user_data: UserCreate):
        return await self.user_service.create_user(user_data)

    # Authenticate user and generate access token
    async def login(self, email: str, password: str) -> TokenResponse:
        try:
            user = await self.user_service.get_user_by_email(email)

        except UserNotFoundError:
            raise InvalidCredentialsError()

        if not verify_password(password, user.hashed_password):
            raise InvalidCredentialsError()

        if not user.is_active:
            raise InvalidCredentialsError()

        access_token = create_access_token(str(user.id))

        return TokenResponse(access_token=access_token, token_type="bearer")
