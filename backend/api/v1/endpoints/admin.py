from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.db import get_async_session
from backend.core.dependencies import require_role
from backend.models.user import User, UserRole
from backend.schemas.user import UserRead

router = APIRouter()


@router.get(
    '/users',
    response_model=list[UserRead],
    dependencies=[Depends(require_role(UserRole.ADMIN))],
    summary='Список пользователей (только для админа)',
)
async def get_users(
    session: AsyncSession = Depends(get_async_session),
) -> list[User]:
    """Возвращает всех пользователей без паролей и их хэшей."""
    result = await session.execute(select(User).order_by(User.id))
    return list(result.scalars().all())
