from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.v1.endpoints.users import register, login as login_by_username
from backend.core.config import settings
from backend.core.db import get_async_session
from backend.core.dependencies import get_current_user
from backend.core.security import create_access_token, verify_password
from backend.models.user import User
from backend.schemas.auth import AuthLogin, AuthLoginResponse
from backend.schemas.user import UserRead,TokenResponse, UserLogin
from backend.core.exceptions import ForbiddenError, ServiceUnavailableError, UnauthorizedError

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
        raise UnauthorizedError('Incorrect email or password')
    if not user.is_active:
        raise ForbiddenError('Account is disabled')
    if not settings.secret_key:
        raise ServiceUnavailableError('Authentication is not configured')

    token = create_access_token(data={
        'sub': user.email,
        'role': user.role,
    })
    return AuthLoginResponse(
        access_token=token, user=UserRead.model_validate(user),
    )


@router.post(
    '/token',
    response_model=TokenResponse,
    summary='OAuth2-вход по логину и паролю (Swagger Authorize)',
)
async def issue_oauth2_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    session: AsyncSession = Depends(get_async_session),
) -> TokenResponse:
    """Принимает OAuth2-форму с общей проверкой входа по username."""
    return await login_by_username(
        user_in=UserLogin(
            username=form_data.username,
            password=form_data.password,
        ),
        session=session,
    )


@router.get('/me', response_model=UserRead)
async def me(current_user: User = Depends(get_current_user)) -> User:
    """Возвращает актуальный профиль владельца Bearer JWT без хэша пароля."""
    return current_user
