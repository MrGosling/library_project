from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.pagination import paginate
from backend.core.db import get_async_session
from backend.core.dependencies import require_role
from backend.core.exceptions import (
    ConflictError,
    NotFoundError,
    ValidationError,
)
from backend.models.author import Author
from backend.models.book import Book
from backend.models.user import UserRole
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
    dependencies=[Depends(require_role(UserRole.ADMIN))],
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
    summary='Список авторов',
)
async def get_authors(
    search: str | None = Query(
        default=None,
        description='Часть полного имени или биографии без учёта регистра.',
    ),
    full_name: str | None = Query(
        default=None,
        description='Полное имя автора целиком.',
    ),
    birth_year: int | None = Query(
        default=None,
        description='Точный год рождения.',
    ),
    birth_year_from: int | None = Query(
        default=None,
        description='Минимальный год рождения включительно.',
    ),
    birth_year_to: int | None = Query(
        default=None,
        description='Максимальный год рождения включительно.',
    ),
    book_id: int | None = Query(
        default=None,
        description='ID книги, автор которой должен попасть в результат.',
    ),
    sort_by: Literal['id', 'full_name', 'birth_year'] = Query(
        default='full_name',
        description='Поле сортировки результатов.',
    ),
    sort_order: Literal['asc', 'desc'] = Query(
        default='asc',
        description='По возрастанию (asc) или по убыванию (desc).',
    ),
    limit: int | None = Query(
        default=None,
        ge=1,
        le=100,
        description='Размер списка при пагинации через limit и offset.',
    ),
    offset: int | None = Query(
        default=None,
        ge=0,
        description='Число записей, пропускаемых после сортировки.',
    ),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=10, ge=1, le=100),
    session: AsyncSession = Depends(get_async_session),
) -> dict | list[Author]:
    """Поиск применяется вместе с фильтрами.

    Пробелы по краям поисковой строки игнорируются. Пустая строка
    отключает поиск. Некорректный диапазон лет возвращает HTTP 422.

    При равных значениях поля сортировки записи упорядочиваются по ID.
    При передаче limit или offset ответ содержит список записей.
    В остальных случаях возвращается страница с общим числом записей.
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
        raise ValidationError('Некорректный диапазон годов рождения')

    # 2. Поиск
    if search and search.strip():
        pattern = f'%{search.strip()}%'

        statement = statement.where(
            or_(
                Author.full_name.ilike(pattern),
                Author.bio.ilike(pattern),
            )
        )

    sort_column = getattr(Author, sort_by)

    if limit is not None or offset is not None:
        order = (
            sort_column.desc() if sort_order == 'desc' else sort_column.asc()
        )
        result = await session.execute(
            statement.order_by(order, Author.id.asc())
            .limit(limit if limit is not None else 20)
            .offset(offset if offset is not None else 0)
        )
        return list(result.scalars().all())

    return await paginate(
        session,
        statement,
        model=Author,
        page=page,
        per_page=per_page,
        sort_column=sort_column,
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
    dependencies=[Depends(require_role(UserRole.ADMIN))],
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
    dependencies=[Depends(require_role(UserRole.ADMIN))],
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
    dependencies=[Depends(require_role(UserRole.ADMIN))],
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

    # Запрещаем удаление автора, у которого есть книги
    statement = select(Book.id).where(Book.author_id == author_id).limit(1)

    result = await session.execute(statement)

    if result.scalar_one_or_none() is not None:
        raise ConflictError('Нельзя удалить автора, у которого есть книги')

    # Защита: нельзя удалить автора, если есть связанные с ним данные
    try:
        await session.delete(author)
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise ConflictError('Нельзя удалить автора: есть связанные данные')

    return None
