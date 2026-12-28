from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.db import get_async_session
from backend.core.security import hash_password, verify_password, create_access_token
from backend.core.exceptions import (
    ConflictError,
    ForbiddenError,
    ServiceUnavailableError,
    UnauthorizedError,
)
from backend.core.dependencies import get_current_user
from backend.core.config import settings
from backend.models.user import User, UserRole
from backend.schemas.user import (
    UserCreate,
    UserLogin,
    UserRead,
    TokenResponse,
    ChangePassword,
    RefreshToken,
)

router = APIRouter()


@router.post(
    '/register', response_model=UserRead, status_code=status.HTTP_201_CREATED
)
async def register(
    user_in: UserCreate,
    session: AsyncSession = Depends(get_async_session),
) -> User:
    """
    Регистрация нового пользователя.
    """
    existing_username = await session.execute(
        select(User).where(User.username == user_in.username)
    )
    if existing_username.scalar_one_or_none() is not None:
        raise ConflictError('Username already registered')

    existing_email = await session.execute(
        select(User).where(User.email == user_in.email)
    )
    if existing_email.scalar_one_or_none() is not None:
        raise ConflictError('Email already registered')

    user = User(
        username=user_in.username,
        email=user_in.email,
        first_name=user_in.first_name,
        last_name=user_in.last_name,
        password=hash_password(user_in.password),
        role=UserRole.READER,
        is_active=True,
        is_superuser=False,
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


@router.post(
    '/login', response_model=TokenResponse, summary='Вход пользователя'
)
async def login(
    user_in: UserLogin,
    session: AsyncSession = Depends(get_async_session),
) -> TokenResponse:
    result = await session.execute(
        select(User).where(User.username == user_in.username)
    )
    user = result.scalar_one_or_none()
    if user is None or not verify_password(user_in.password, user.password):
        raise UnauthorizedError('Invalid username or password')
    if not user.is_active:
        raise ForbiddenError('Account is disabled')
    if not settings.secret_key:
        raise ServiceUnavailableError('Authentication is not configured')
    return TokenResponse(
        access_token=create_access_token(
            {
                'sub': user.email,
                'role': user.role,
            }
        )
    )


@router.post(
    '/change-password', response_model=UserRead, summary='Смена пароля'
)
async def change_password(
    data: ChangePassword,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
) -> User:
    if data.username != current_user.username:
        raise ForbiddenError('Cannot change another user password')
    result = await session.execute(
        select(User).where(User.username == data.username)
    )
    user = result.scalar_one_or_none()
    if user is None or not verify_password(data.old_password, user.password):
        raise UnauthorizedError('Invalid username or password')
    user.password = hash_password(data.new_password)
    await session.commit()
    await session.refresh(user)
    return user


@router.post(
    '/refresh-token', response_model=TokenResponse, summary='Обновление токена'
)
async def refresh_token(
    data: RefreshToken,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
) -> TokenResponse:
    token_user = await get_current_user(token=data.token, session=session)
    if token_user.id != current_user.id:
        raise ForbiddenError('Cannot refresh for another user')
    return TokenResponse(
        access_token=create_access_token(
            {
                'sub': token_user.email,
                'role': token_user.role,
            }
        )
    )
