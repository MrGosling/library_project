from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.pagination import paginate
from backend.core.db import get_async_session
from backend.core.exceptions import NotFoundError, ValidationError
from backend.core.dependencies import get_current_user, require_role
from backend.models.author import Author
from backend.models.book import Book, book_category, book_genre
from backend.models.user import UserRole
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
    dependencies=[Depends(require_role(UserRole.ADMIN))],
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
    dependencies=[Depends(get_current_user)],
)
async def get_books(
    search: str | None = Query(
        default=None,
        description='Часть названия или описания книги без учёта регистра.',
    ),
    title: str | None = Query(
        default=None,
        description='Точное название книги.',
    ),
    author_id: int | None = Query(
        default=None,
        description='ID автора книги.',
    ),
    category_id: int | None = Query(
        default=None,
        description='ID категории, к которой относится книга.',
    ),
    genre_id: int | None = Query(
        default=None,
        description='ID жанра книги.',
    ),
    pub_year: int | None = Query(
        default=None,
        description='Точный год издания.',
    ),
    pub_year_from: int | None = Query(
        default=None,
        description='Минимальный год издания включительно.',
    ),
    pub_year_to: int | None = Query(
        default=None,
        description='Максимальный год издания включительно.',
    ),
    sort_by: Literal['id', 'title', 'pub_year', 'author_id'] = Query(
        default='id',
        description='Поле сортировки результатов.',
    ),
    sort_order: Literal['asc', 'desc'] = Query(
        default='asc',
        description='По возрастанию (asc) или по убыванию (desc).',
    ),
    limit: int | None = Query(
        default=None, ge=1, le=100,
        description='Размер списка при пагинации через limit и offset.',
    ),
    offset: int | None = Query(
        default=None, ge=0,
        description='Число записей, пропускаемых после сортировки.',
    ),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=10, ge=1, le=100),
    session: AsyncSession = Depends(get_async_session),
) -> dict | list[Book]:
    """Поиск применяется вместе с фильтрами.

    Пробелы по краям поисковой строки игнорируются. Пустая строка
    отключает поиск. Некорректный диапазон лет возвращает HTTP 422.

    При равных значениях поля сортировки записи упорядочиваются по ID.
    При передаче limit или offset ответ содержит список записей.
    В остальных случаях возвращается страница с общим числом записей.
    """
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
        raise ValidationError('Некорректный диапазон годов издания')

    # 2. Поиск
    if search and search.strip():
        pattern = f'%{search.strip()}%'

        statement = statement.where(
            or_(
                Book.title.ilike(pattern),
                Book.description.ilike(pattern),
            )
        )

    sort_column = getattr(Book, sort_by)

    if limit is not None or offset is not None:
        order = (
            sort_column.desc() if sort_order == 'desc' else sort_column.asc()
        )
        result = await session.execute(
            statement.order_by(order, Book.id.asc())
            .limit(limit if limit is not None else 20)
            .offset(offset if offset is not None else 0)
        )
        return list(result.scalars().all())

    return await paginate(
        session,
        statement,
        model=Book,
        page=page,
        per_page=per_page,
        sort_column=sort_column,
        sort_order=sort_order,
    )


@router.get(
    '/{book_id}',
    response_model=BookRead,
    summary='Получить книгу по ID',
    dependencies=[Depends(get_current_user)],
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
    dependencies=[Depends(require_role(UserRole.ADMIN))],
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
    dependencies=[Depends(require_role(UserRole.ADMIN))],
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
    dependencies=[Depends(require_role(UserRole.ADMIN))],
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
