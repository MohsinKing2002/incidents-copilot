from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import InvalidCredentialsError, UserNotFoundError
from app.core.security import decode_access_token
from app.db.dependencies import get_db
from app.models import User
from app.services import UserService

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)], db: AsyncSession = Depends(get_db)
) -> User:

    # 1. Decode token
    try:
        payload = decode_access_token(token)

        subject = payload.get("sub")

        if not isinstance(subject, str):
            raise InvalidCredentialsError()

        user_id = UUID(subject)

    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise InvalidCredentialsError()

    # 2. Retrieve user info from token - 'sub'
    user_service = UserService(db)

    try:
        user = await user_service.get_user_by_id(user_id)

    except (UserNotFoundError, ValueError):
        raise InvalidCredentialsError()

    if not user.is_active:
        raise InvalidCredentialsError()

    return user
