from fastapi import Depends

from app.api.dependencies.auth import get_current_user
from app.core.exceptions import InsufficientPermissionError
from app.models import User


def require_roles(*allowed_roles: str):

    async def role_checker(current_user: User = Depends(get_current_user)) -> User:

        if current_user.role not in allowed_roles:
            raise InsufficientPermissionError()

        return current_user

    return role_checker
