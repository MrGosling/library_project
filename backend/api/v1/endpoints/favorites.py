from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.db import get_async_session
from backend.core.dependencies import get_current_user
from backend.core.exceptions import NotFoundError
from backend.models.favorite import Favorite
from backend.models.user import User
from backend.schemas.favorite import FavoriteCreate, FavoriteRead, FavoriteUpdate

router = APIRouter()


async def get_favorite_or_404(favorite_id: int, session: AsyncSession, current_user: User,) -> Favorite:
    favorite = await session.get(Favorite, favorite_id)
    if favorite is None or favorite.user_id != current_user.id:
        raise NotFoundError('Favorite not found')
    return favorite


@router.get('/', response_model=list[FavoriteRead], summary='Список избранного')
async def get_favorites(current_user: User = Depends(get_current_user), session: AsyncSession = Depends(get_async_session)) -> list[FavoriteRead]:
    result = await session.execute(select(Favorite).where(Favorite.user_id == current_user.id))
    return result.scalars().all()


@router.get('/{favorite_id}', response_model=FavoriteRead, summary='Получить избранное')
async def get_favorite(favorite_id: int, current_user: User = Depends(get_current_user), session: AsyncSession = Depends(get_async_session)) -> FavoriteRead:
    return await get_favorite_or_404(favorite_id, session, current_user)


@router.post('/', response_model=FavoriteRead, status_code=status.HTTP_201_CREATED, summary='Добавить в избранное')
async def create_favorite(data: FavoriteCreate, current_user: User = Depends(get_current_user), session: AsyncSession = Depends(get_async_session)) -> FavoriteRead:
    favorite = Favorite(**data.model_dump(), user_id=current_user.id)
    session.add(favorite)
    await session.commit()
    await session.refresh(favorite)
    return favorite


@router.patch('/{favorite_id}', response_model=FavoriteRead, summary='Отметить прочитанное')
async def update_favorite(favorite_id: int, data: FavoriteUpdate, current_user: User = Depends(get_current_user), session: AsyncSession = Depends(get_async_session)) -> FavoriteRead:
    favorite = await get_favorite_or_404(favorite_id, session, current_user)
    favorite.is_read = data.is_read
    await session.commit()
    await session.refresh(favorite)
    return favorite


@router.delete('/{favorite_id}', status_code=status.HTTP_204_NO_CONTENT, summary='Удалить из избранного')
async def delete_favorite(favorite_id: int, current_user: User = Depends(get_current_user), session: AsyncSession = Depends(get_async_session)) -> None:
    favorite = await get_favorite_or_404(favorite_id, session, current_user)
    await session.delete(favorite)
    await session.commit()
