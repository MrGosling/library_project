from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.db import get_async_session
from backend.core.exceptions import ConflictError, NotFoundError
from backend.core.dependencies import require_role
from backend.models.genre import Genre
from backend.models.user import UserRole
from backend.schemas.genre import GenreCreate, GenreRead

router = APIRouter()


async def get_genre_or_404(
    genre_id: int,
    session: AsyncSession,
) -> Genre:
    """Получить жанр по ID или вернуть 404."""
    genre = await session.get(Genre, genre_id)
    if genre is None:
        raise NotFoundError('Genre not found')
    return genre


@router.get(
    '/',
    response_model=list[GenreRead],
    summary='Список жанров',
    description='Возвращает все жанры из базы данных.',
)
async def get_genres(
    session: AsyncSession = Depends(get_async_session),
) -> list[GenreRead]:
    """Получить список всех жанров."""
    result = await session.execute(select(Genre))
    return result.scalars().all()


@router.get(
    '/{genre_id}',
    response_model=GenreRead,
    summary='Получить жанр',
    description='Возвращает жанр по его ID.',
)
async def get_genre(
    genre_id: int,
    session: AsyncSession = Depends(get_async_session),
) -> GenreRead:
    """Получить жанр по ID."""
    return await get_genre_or_404(genre_id, session)


@router.post(
    '/',
    response_model=GenreRead,
    status_code=status.HTTP_201_CREATED,
    summary='Создать жанр',
    description='Создаёт новый жанр. Имя должно быть уникальным.',
    dependencies=[Depends(require_role(UserRole.ADMIN))],
)
async def create_genre(
    data: GenreCreate,
    session: AsyncSession = Depends(get_async_session),
) -> GenreRead:
    """Создать новый жанр с проверкой уникальности имени."""
    existing = await session.execute(
        select(Genre).where(Genre.name == data.name)
    )
    if existing.scalar_one_or_none() is not None:
        raise ConflictError('Genre with this name already exists')
    genre = Genre(**data.model_dump())
    session.add(genre)
    await session.commit()
    await session.refresh(genre)
    return genre


@router.delete(
    '/{genre_id}',
    status_code=status.HTTP_204_NO_CONTENT,
    summary='Удалить жанр',
    description='Удаляет жанр по ID.',
    dependencies=[Depends(require_role(UserRole.ADMIN))],
)
async def delete_genre(
    genre_id: int,
    session: AsyncSession = Depends(get_async_session),
) -> None:
    """Удалить жанр по ID."""
    genre = await get_genre_or_404(genre_id, session)
    await session.delete(genre)
    await session.commit()
