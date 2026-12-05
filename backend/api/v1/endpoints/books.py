from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.db import get_async_session
from backend.models.author import Author
from backend.models.book import Book, book_category, book_genre
from backend.schemas.book import BookCreate, BookRead, BookUpdate

router = APIRouter()


def book_or_404(book: Book | None) -> Book:
    """Возвращает книгу или ошибку 404."""
    if book is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Книга не найдена',
        )
    return book


async def check_author_exists(author_id: int, session: AsyncSession) -> Author:
    """Проверить, что автор существует, или вернуть 404."""
    author = await session.get(Author, author_id)
    if author is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Автор не найден',
        )
    return author


@router.post(
    '',
    response_model=BookRead,
    status_code=status.HTTP_201_CREATED,
    summary='Создать книгу',
)
async def create_book(
    book_data: BookCreate,
    session: AsyncSession = Depends(get_async_session),
) -> Book:
    """Создать книгу с проверкой существования автора."""
    await check_author_exists(book_data.author_id, session)

    book = Book(**book_data.model_dump())
    session.add(book)
    await session.commit()
    await session.refresh(book)
    return book


@router.get(
    '',
    response_model=list[BookRead],
    summary='Список книг',
)
async def get_books(
    search: str | None = Query(
        default=None, description='Поиск по названию книги'
    ),
    title: str | None = Query(default=None),
    author_id: int | None = Query(
        default=None, description='Фильтр по автору'
    ),
    category_id: int | None = Query(
        default=None, description='Фильтр по категории'
    ),
    genre_id: int | None = Query(default=None),
    pub_year: int | None = Query(
        default=None, description='Фильтр по году издания'
    ),
    pub_year_from: int | None = Query(default=None),
    pub_year_to: int | None = Query(default=None),
    sort_by: Literal['id', 'title', 'pub_year'] = Query(default='id'),
    sort_order: Literal['asc', 'desc'] = Query(default='asc'),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_async_session),
) -> list[Book]:
    statement = select(Book)

    # 1. Фильтрация
    if title is not None:
        statement = statement.where(Book.title == title)

    if author_id is not None:
        statement = statement.where(Book.author_id == author_id)

    if pub_year is not None:
        statement = statement.where(Book.pub_year == pub_year)

    if pub_year_from is not None:
        statement = statement.where(Book.pub_year >= pub_year_from)

    if pub_year_to is not None:
        statement = statement.where(Book.pub_year <= pub_year_to)

    if category_id is not None:
        statement = statement.join(book_category).where(
            book_category.c.category_id == category_id
        )

    if genre_id is not None:
        statement = statement.join(book_genre).where(
            book_genre.c.genre_id == genre_id
        )

    # Проверка диапазона издания
    if (
        pub_year_from is not None
        and pub_year_to is not None
        and pub_year_from > pub_year_to
    ):
        raise HTTPException(
            status_code=422,
            detail='Некорректный диапазон годов издания',
        )

    # 2. Поиск
    if search and search.strip():
        pattern = f'%{search.strip()}%'

        statement = statement.where(
            or_(
                Book.title.ilike(pattern),
                Book.description.ilike(pattern),
            )
        )

    # 3. Сортировка
    sort_columns = {
        'id': Book.id,
        'title': Book.title,
        'pub_year': Book.pub_year,
    }

    column = sort_columns[sort_by]

    if sort_order == 'desc':
        statement = statement.order_by(column.desc())
    else:
        statement = statement.order_by(column.asc())

    if sort_by != 'id':
        statement = statement.order_by(Book.id.asc())

    # 4. Пагинация
    statement = statement.limit(limit).offset(offset)
    result = await session.execute(statement)
    return list(result.scalars().all())


@router.get(
    '/{book_id}',
    response_model=BookRead,
    summary='Получить книгу по ID',
)
async def get_book(
    book_id: int,
    session: AsyncSession = Depends(get_async_session),
) -> Book:
    """Вернуть книгу по ID."""
    book = await session.get(Book, book_id)
    return book_or_404(book)


@router.put(
    '/{book_id}',
    response_model=BookRead,
    summary='Полностью обновить книгу',
)
async def replace_book(
    book_id: int,
    book_data: BookCreate,
    session: AsyncSession = Depends(get_async_session),
) -> Book:
    """Заменить все поля книги с проверкой существования автора."""
    book = await session.get(Book, book_id)
    book = book_or_404(book)
    await check_author_exists(book_data.author_id, session)

    for field, value in book_data.model_dump().items():
        setattr(book, field, value)

    await session.commit()
    await session.refresh(book)
    return book


@router.patch(
    '/{book_id}',
    response_model=BookRead,
    summary='Частично обновить книгу',
)
async def update_book(
    book_id: int,
    book_data: BookUpdate,
    session: AsyncSession = Depends(get_async_session),
) -> Book:
    """Обновить только переданные поля книги."""
    book = await session.get(Book, book_id)
    book = book_or_404(book)

    update_data = book_data.model_dump(exclude_unset=True)
    if update_data.get('author_id') is not None:
        await check_author_exists(update_data['author_id'], session)

    for field, value in update_data.items():
        setattr(book, field, value)

    await session.commit()
    await session.refresh(book)
    return book


@router.delete(
    '/{book_id}',
    status_code=status.HTTP_204_NO_CONTENT,
    summary='Удалить книгу',
)
async def delete_book(
    book_id: int,
    session: AsyncSession = Depends(get_async_session),
) -> None:
    """Удалить книгу по ID."""
    book = await session.get(Book, book_id)
    book = book_or_404(book)

    await session.delete(book)
    await session.commit()
    return None
