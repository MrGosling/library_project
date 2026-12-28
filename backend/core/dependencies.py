from collections.abc import Callable

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import settings
from backend.core.db import get_async_session
from backend.core.exceptions import ForbiddenError, ServiceUnavailableError, UnauthorizedError
from backend.models.user import User, UserRole


oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl='/api/v1/auth/token',
    auto_error=False,
    description='Вход по username и паролю. JWT передаётся как Bearer-токен.',
)


def get_bearer_token(token: str | None = Depends(oauth2_scheme)) -> str:
    if not token:
        raise UnauthorizedError('Not authenticated')
    return token


async def get_current_user(
    token: str = Depends(get_bearer_token),
    session: AsyncSession = Depends(get_async_session),
) -> User:
    """Проверяет JWT (sub — email) и возвращает активного пользователя БД."""
    if not settings.secret_key:
        raise ServiceUnavailableError('Authentication is not configured')

    credentials_exception = UnauthorizedError('Could not validate credentials')
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.algorithm],
            options={'require_exp': True},
        )
        email = payload.get('sub')
        if not isinstance(email, str) or not email.strip():
            raise credentials_exception
    except JWTError as exc:
        raise credentials_exception from exc

    result = await session.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if user is None:
        raise credentials_exception
    if not user.is_active:
        raise ForbiddenError('Account is disabled')
    return user


def require_role(required_role: UserRole) -> Callable[..., User]:
    """Создаёт зависимость с иерархией ролей ADMIN > READER."""
    role_hierarchy = {UserRole.READER: 0, UserRole.ADMIN: 1}
    required_level = role_hierarchy[UserRole(required_role)]

    def role_checker(
        current_user: User = Depends(get_current_user),
    ) -> User:
        user_level = role_hierarchy.get(current_user.role, -1)
        if user_level < required_level:
            raise ForbiddenError(
                f'Requires {UserRole(required_role).value} role or higher'
            )
        return current_user

    return role_checker
