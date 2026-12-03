from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.pagination import paginate
from backend.core.db import get_async_session
from backend.core.exceptions import ConflictError, NotFoundError
from backend.models.author import Author
from backend.schemas.author import AuthorCreate, AuthorRead, AuthorUpdate
from backend.schemas.pagination import Page

router = APIRouter()


def author_or_404(author: Author | None) -> Author:
    """
    Helper: Возвращает автора или ошибку 404.
    """
    if author is None:
        raise NotFoundError('Автор не найден')

    return author


# Создать автора
@router.post(
    '',
    response_model=AuthorRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_author(
    author_data: AuthorCreate,
    session: AsyncSession = Depends(get_async_session),
) -> Author:
    """
    Создает автора.
    """
    author = Author(**author_data.model_dump())

    session.add(author)
    await session.commit()
    await session.refresh(author)

    return author


# Получить авторов
@router.get(
    '',
    response_model=Page[AuthorRead] | list[AuthorRead],
)
async def get_authors(
    search: str | None = Query(
        default=None, description='Поиск по ФИО автора'
    ),
    limit: int | None = Query(default=None, ge=1, le=100),
    offset: int | None = Query(default=None, ge=0),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=10, ge=1, le=100),
    sort_by: Literal['id', 'full_name', 'birth_year'] = Query(default='full_name'),
    sort_order: Literal['asc', 'desc'] = Query(default='asc'),
    session: AsyncSession = Depends(get_async_session),
) -> dict | list[Author]:
    """
    Возвращает список авторов.
    """
    statement = select(Author)

    if search:
        statement = statement.where(Author.full_name.ilike(f'%{search}%'))

    # Старые запросы фронтенда остаются совместимыми: возвращаем массив.
    if limit is not None or offset is not None:
        statement = statement.order_by(Author.full_name, Author.id)
        result = await session.execute(
            statement.limit(limit if limit is not None else 20)
            .offset(offset if offset is not None else 0)
        )
        return list(result.scalars().all())

    # Новый формат для практической работы.
    return await paginate(
        session,
        statement,
        model=Author,
        page=page,
        per_page=per_page,
        sort_column=getattr(Author, sort_by),
        sort_order=sort_order,
    )


# Получить автора по айди
@router.get(
    '/{author_id}',
    response_model=AuthorRead,
)
async def get_author(
    author_id: int,
    session: AsyncSession = Depends(get_async_session),
) -> Author:
    """
    Возвращает автора по идентификатору (id).
    """
    author = await session.get(Author, author_id)

    return author_or_404(author)


# Полностью обновить автора
@router.put(
    '/{author_id}',
    response_model=AuthorRead,
)
async def replace_author(
    author_id: int,
    author_data: AuthorCreate,
    session: AsyncSession = Depends(get_async_session),
) -> Author:
    """
    Заменяет все поля автора.
    """
    author = await session.get(Author, author_id)
    author = author_or_404(author)

    for field, value in author_data.model_dump().items():
        setattr(author, field, value)

    await session.commit()
    await session.refresh(author)

    return author


# Обновить информацию у автора
@router.patch(
    '/{author_id}',
    response_model=AuthorRead,
)
async def update_author(
    author_id: int,
    author_data: AuthorUpdate,
    session: AsyncSession = Depends(get_async_session),
) -> Author:
    """
    Обновляет информацию об авторе.
    """
    author = await session.get(Author, author_id)
    author = author_or_404(author)

    update_data = author_data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(author, field, value)

    await session.commit()
    await session.refresh(author)

    return author


# Удалить автора
@router.delete(
    '/{author_id}',
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_author(
    author_id: int,
    session: AsyncSession = Depends(get_async_session),
) -> None:
    """
    Удаляет автора по идентификатору (id).
    """
    author = await session.get(Author, author_id)
    author = author_or_404(author)

    # Защита: нельзя удалить автора, если есть связанные с ним данные
    try:
        await session.delete(author)
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise ConflictError('Нельзя удалить автора: есть связанные данные')

    return None
