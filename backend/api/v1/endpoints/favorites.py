from fastapi import APIRouter, BackgroundTasks, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.db import get_async_session
from backend.core.dependencies import get_current_user
from backend.core.exceptions import NotFoundError
from backend.models.favorite import Favorite, ReadingStatus
from backend.models.reading_history import ReadingHistory
from backend.models.user import User
from backend.schemas.favorite import (
    FavoriteCreate,
    FavoriteRead,
    FavoriteStatusUpdate,
    FavoriteUpdate,
    ReadingHistoryRead,
)
from backend.services.reading_status import (
    change_reading_status,
    record_initial_read,
)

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
    favorite = Favorite(
        **data.model_dump(),
        user_id=current_user.id,
        status=ReadingStatus.READ if data.is_read else ReadingStatus.WANT,
    )
    session.add(favorite)
    if favorite.status == ReadingStatus.READ:
        await session.flush()
        await record_initial_read(session, favorite)
    await session.commit()
    await session.refresh(favorite)
    return favorite


@router.patch(
    '/{favorite_id}/status',
    response_model=FavoriteRead,
    summary='Сменить статус чтения',
    description=(
        'Разрешённые переходы: want → reading/read/abandoned, '
        'reading → read/abandoned, read → reading, '
        'abandoned → reading/want. Недопустимый переход — 422, '
        'запись изменена другим запросом — 409.'
    ),
)
async def update_favorite_status(
    favorite_id: int,
    data: FavoriteStatusUpdate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
) -> FavoriteRead:
    return await change_reading_status(
        session, favorite_id, current_user.id, data.status, background_tasks
    )


@router.get(
    '/{favorite_id}/history',
    response_model=list[ReadingHistoryRead],
    summary='История смены статусов чтения',
)
async def get_favorite_history(
    favorite_id: int,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
) -> list[ReadingHistory]:
    await get_favorite_or_404(favorite_id, session, current_user)
    result = await session.execute(
        select(ReadingHistory)
        .where(ReadingHistory.favorite_id == favorite_id)
        .order_by(ReadingHistory.id)
    )
    return result.scalars().all()


@router.patch('/{favorite_id}', response_model=FavoriteRead, summary='Отметить прочитанное')
async def update_favorite(
    favorite_id: int,
    data: FavoriteUpdate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
) -> FavoriteRead:
    favorite = await get_favorite_or_404(favorite_id, session, current_user)
    if favorite.is_read == data.is_read:
        return favorite
    new_status = ReadingStatus.READ if data.is_read else ReadingStatus.WANT
    return await change_reading_status(
        session, favorite_id, current_user.id, new_status, background_tasks
    )


@router.delete('/{favorite_id}', status_code=status.HTTP_204_NO_CONTENT, summary='Удалить из избранного')
async def delete_favorite(favorite_id: int, current_user: User = Depends(get_current_user), session: AsyncSession = Depends(get_async_session)) -> None:
    favorite = await get_favorite_or_404(favorite_id, session, current_user)
    await session.delete(favorite)
    await session.commit()
