from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import get_current_user
from app.db.dependencies import get_db
from app.models import User
from app.schemas.user import TokenResponse, UserCreate, UserResponse
from app.services import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


# Register user
@router.post(
    "/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED
)
async def register_user(data: UserCreate, db: AsyncSession = Depends(get_db)):
    auth_service = AuthService(db)

    user = await auth_service.register(data)

    return user


# Login user
@router.post("/login", response_model=TokenResponse, status_code=status.HTTP_200_OK)
async def login_user(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: AsyncSession = Depends(get_db),
):
    auth_service = AuthService(db)

    token = await auth_service.login(
        email=form_data.username, password=form_data.password
    )

    return token


# Retrieve authenticated user
@router.get("/me", response_model=UserResponse, status_code=status.HTTP_200_OK)
async def get_me(current_user: User = Depends(get_current_user)):
    return current_user
