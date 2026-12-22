from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.v1.endpoints.users import register
from backend.core.config import settings
from backend.core.db import get_async_session
from backend.core.dependencies import get_current_user
from backend.core.security import create_access_token, verify_password
from backend.models.user import User
from backend.schemas.auth import AuthLogin, AuthLoginResponse
from backend.schemas.user import UserRead

router = APIRouter()

router.add_api_route(
    '/register', register, methods=['POST'], response_model=UserRead,
    status_code=status.HTTP_201_CREATED, summary='Регистрация пользователя',
)


@router.post('/login', response_model=AuthLoginResponse)
async def login(
    data: AuthLogin,
    session: AsyncSession = Depends(get_async_session),
) -> AuthLoginResponse:
    """Вход по email и паролю с выдачей JWT access-токена."""
    result = await session.execute(select(User).where(User.email == data.email))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(data.password, user.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Incorrect email or password',
            headers={'WWW-Authenticate': 'Bearer'},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail='Account is disabled',
        )
    if not settings.secret_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail='Authentication is not configured',
        )

    token = create_access_token(data={
        'sub': user.email,
        'role': user.role,
    })
    return AuthLoginResponse(
        access_token=token, user=UserRead.model_validate(user),
    )


@router.get('/me', response_model=UserRead)
async def me(current_user: User = Depends(get_current_user)) -> User:
    """Возвращает актуальный профиль владельца Bearer JWT без хэша пароля."""
    return current_user
