from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.pagination import paginate
from backend.core.db import get_async_session
from backend.core.exceptions import NotFoundError
from backend.models.author import Author
from backend.models.book import Book, book_category
from backend.schemas.book import BookCreate, BookRead, BookUpdate
from backend.schemas.pagination import Page

router = APIRouter()


def book_or_404(book: Book | None) -> Book:
    """Возвращает книгу или ошибку 404."""
    if book is None:
        raise NotFoundError('Книга не найдена')
    return book


async def check_author_exists(author_id: int, session: AsyncSession) -> Author:
    """Проверить, что автор существует, или вернуть 404."""
    author = await session.get(Author, author_id)
    if author is None:
        raise NotFoundError('Автор не найден')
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
    response_model=Page[BookRead] | list[BookRead],
    summary='Список книг',
)
async def get_books(
    search: str | None = Query(default=None, description='Поиск по названию книги'),
    author_id: int | None = Query(default=None, description='Фильтр по автору'),
    category_id: int | None = Query(default=None, description='Фильтр по категории'),
    pub_year: int | None = Query(default=None, description='Фильтр по году издания'),
    limit: int | None = Query(default=None, ge=1, le=100),
    offset: int | None = Query(default=None, ge=0),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=10, ge=1, le=100),
    sort_by: Literal['id', 'title', 'pub_year', 'author_id'] = Query(default='id'),
    sort_order: Literal['asc', 'desc'] = Query(default='asc'),
    session: AsyncSession = Depends(get_async_session),
) -> dict | list[Book]:
    statement = select(Book)

    if search:
        statement = statement.where(Book.title.ilike(f'%{search}%'))
    if author_id is not None:
        statement = statement.where(Book.author_id == author_id)
    if pub_year is not None:
        statement = statement.where(Book.pub_year == pub_year)
    if category_id is not None:
        statement = statement.join(book_category, Book.id == book_category.c.book_id).where(
            book_category.c.category_id == category_id
        )

    # Старые запросы фронтенда остаются совместимыми: возвращаем массив.
    if limit is not None or offset is not None:
        statement = statement.order_by(Book.id)
        result = await session.execute(
            statement.limit(limit if limit is not None else 20)
            .offset(offset if offset is not None else 0)
        )
        return list(result.scalars().all())

    # Новый формат для практической работы.
    return await paginate(
        session,
        statement,
        model=Book,
        page=page,
        per_page=per_page,
        sort_column=getattr(Book, sort_by),
        sort_order=sort_order,
    )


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
