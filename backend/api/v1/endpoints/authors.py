from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.db import get_async_session
from backend.models.author import Author
from backend.models.book import Book
from backend.schemas.author import AuthorCreate, AuthorRead, AuthorUpdate

router = APIRouter()


def author_or_404(author: Author | None) -> Author:
    """
    Helper: Возвращает автора или ошибку 404.
    """
    if author is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Автор не найден',
        )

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
    response_model=list[AuthorRead],
)
async def get_authors(
    search: str | None = Query(default=None),
    full_name: str | None = Query(default=None),
    birth_year: int | None = Query(default=None),
    birth_year_from: int | None = Query(default=None),
    birth_year_to: int | None = Query(default=None),
    book_id: int | None = Query(default=None),
    sort_by: Literal['id', 'full_name', 'birth_year'] = Query(
        default='full_name'
    ),
    sort_order: Literal['asc', 'desc'] = Query(default='asc'),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_async_session),
) -> list[Author]:
    """
    Возвращает список авторов.
    """
    statement = select(Author)

    # 1. Фильтрация
    if full_name is not None:
        statement = statement.where(Author.full_name == full_name)

    if birth_year is not None:
        statement = statement.where(Author.birth_year == birth_year)

    if birth_year_from is not None:
        statement = statement.where(Author.birth_year >= birth_year_from)

    if birth_year_to is not None:
        statement = statement.where(Author.birth_year <= birth_year_to)

    if book_id is not None:
        statement = statement.where(Author.books.any(Book.id == book_id))

    # Проверка диапазона
    if (
        birth_year_from is not None
        and birth_year_to is not None
        and birth_year_from > birth_year_to
    ):
        raise HTTPException(
            status_code=422,
            detail='Некорректный диапазон годов рождения',
        )

    # 2. Поиск
    if search and search.strip():
        pattern = f'%{search.strip()}%'

        statement = statement.where(
            or_(
                Author.full_name.ilike(pattern),
                Author.bio.ilike(pattern),
            )
        )

    # 3. Сортировка
    sort_columns = {
        'id': Author.id,
        'full_name': Author.full_name,
        'birth_year': Author.birth_year,
    }

    column = sort_columns[sort_by]

    if sort_order == 'desc':
        statement = statement.order_by(column.desc())
    else:
        statement = statement.order_by(column.asc())

    if sort_by != 'id':
        statement = statement.order_by(Author.id.asc())

    # 4. Пагинация
    statement = statement.limit(limit).offset(offset)
    result = await session.execute(statement)
    return list(result.scalars().all())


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
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail='Нельзя удалить автора: есть связанные данные',
        )

    return None
