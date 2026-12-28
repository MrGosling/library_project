from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.db import get_async_session
from backend.core.dependencies import require_role
from backend.models.author import Author
from backend.models.book import Book, book_genre
from backend.models.favorite import Favorite
from backend.models.genre import Genre
from backend.models.review import Review
from backend.models.user import User, UserRole
from backend.schemas.stats import (
    GenreBooksCount,
    StatsRead,
    StatsTotals,
    TopBookRead,
)

router = APIRouter()


async def count_rows(model, session: AsyncSession) -> int:
    """Посчитать количество записей в таблице."""
    result = await session.execute(select(func.count()).select_from(model))
    return result.scalar_one()


@router.get(
    '/',
    response_model=StatsRead,
    summary='Общая статистика',
    description=(
        'Возвращает количество записей, средний рейтинг отзывов '
        'и количество книг в каждом жанре.'
    ),
    dependencies=[Depends(require_role(UserRole.ADMIN))],
)
async def get_stats(
    session: AsyncSession = Depends(get_async_session),
) -> StatsRead:
    """Собрать общую статистику библиотеки."""
    totals = StatsTotals(
        books=await count_rows(Book, session),
        authors=await count_rows(Author, session),
        reviews=await count_rows(Review, session),
        users=await count_rows(User, session),
        favorites=await count_rows(Favorite, session),
    )

    # Среднее по числовому полю: рейтинг отзывов (None, если отзывов нет)
    avg_result = await session.execute(select(func.avg(Review.rating)))
    avg_rating = avg_result.scalar_one()
    if avg_rating is not None:
        avg_rating = round(float(avg_rating), 2)

    # Группировка: сколько книг в каждом жанре (жанры без книг тоже попадают)
    books_count = func.count(book_genre.c.book_id).label('books_count')
    genres_result = await session.execute(
        select(Genre.id, Genre.name, books_count)
        .outerjoin(book_genre, Genre.id == book_genre.c.genre_id)
        .group_by(Genre.id, Genre.name)
        .order_by(books_count.desc(), Genre.name)
    )
    books_by_genre = [
        GenreBooksCount(genre_id=genre_id, genre=name, books_count=count)
        for genre_id, name, count in genres_result.all()
    ]

    return StatsRead(
        totals=totals,
        avg_rating=avg_rating,
        books_by_genre=books_by_genre,
    )


@router.get(
    '/top-books',
    response_model=list[TopBookRead],
    summary='Топ книг по популярности',
    description=(
        'Отчёт: книги, которые чаще всего добавляют в избранное. '
        'При равенстве — по возрастанию ID.'
    ),
    dependencies=[Depends(require_role(UserRole.ADMIN))],
)
async def get_top_books(
    limit: int = Query(default=5, ge=1, le=20, description='Размер топа'),
    session: AsyncSession = Depends(get_async_session),
) -> list[TopBookRead]:
    """Вернуть самые популярные книги по количеству добавлений в избранное."""
    favorites_count = func.count(Favorite.id).label('favorites_count')
    result = await session.execute(
        select(Book.id, Book.title, favorites_count)
        .join(Favorite, Favorite.book_id == Book.id)
        .group_by(Book.id, Book.title)
        .order_by(favorites_count.desc(), Book.id)
        .limit(limit)
    )
    return [
        TopBookRead(book_id=book_id, title=title, favorites_count=count)
        for book_id, title, count in result.all()
    ]
