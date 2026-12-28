from collections.abc import AsyncIterator

import httpx
import pytest
import pytest_asyncio
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool
from conftest import library_admin

import backend.models  # noqa: F401 — регистрируем все модели в Base.metadata
from backend.api.v1.endpoints.stats import router as stats_router
from backend.core.db import Base, get_async_session
from backend.core.dependencies import get_current_user
from backend.models.author import Author
from backend.models.book import Book
from backend.models.favorite import Favorite
from backend.models.genre import Genre
from backend.models.review import Review
from backend.models.user import User

# Статистика считается SQL-запросами (COUNT, AVG, GROUP BY),
# поэтому тесты работают с настоящей базой SQLite в памяти.


async def seed(session) -> None:
    """Заполнить базу: 3 книги, 2 жанра, 3 читателя, избранное и отзывы."""
    author = Author(full_name='Тестовый автор', birth_year=1900)
    novel = Genre(name='Роман')
    drama = Genre(name='Драма')
    detective = Genre(name='Детектив')  # жанр без книг
    session.add_all([author, novel, drama, detective])
    await session.flush()

    book_a = Book(title='Книга A', pub_year=2000, author_id=author.id)
    book_b = Book(title='Книга B', pub_year=2001, author_id=author.id)
    book_c = Book(title='Книга C', pub_year=2002, author_id=author.id)
    book_a.genres = [novel]
    book_b.genres = [novel, drama]
    book_c.genres = [novel]
    users = [
        User(
            username=f'reader{i}', email=f'reader{i}@example.com', password='x'
        )
        for i in range(1, 4)
    ]
    session.add_all([book_a, book_b, book_c, *users])
    await session.flush()

    # Книга B — 3 раза в избранном, A — 1 раз, C — ни разу
    session.add_all(
        [Favorite(user_id=u.id, book_id=book_b.id) for u in users]
        + [Favorite(user_id=users[0].id, book_id=book_a.id, is_read=True)]
    )
    session.add_all(
        [
            Review(rating=5, book_id=book_b.id, user_id=users[0].id),
            Review(rating=4, book_id=book_b.id, user_id=users[1].id),
            Review(rating=3, book_id=book_a.id, user_id=users[0].id),
        ]
    )
    await session.commit()


async def make_client(with_data: bool) -> AsyncIterator[httpx.AsyncClient]:
    engine = create_async_engine(
        'sqlite+aiosqlite://',
        connect_args={'check_same_thread': False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_maker = async_sessionmaker(engine, expire_on_commit=False)
    if with_data:
        async with session_maker() as session:
            await seed(session)

    app = FastAPI()
    app.dependency_overrides[get_current_user] = library_admin
    app.include_router(stats_router, prefix='/api/v1/stats')

    async def override_get_async_session():
        async with session_maker() as session:
            yield session

    app.dependency_overrides[get_async_session] = override_get_async_session

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport, base_url='http://test', follow_redirects=True
    ) as client:
        yield client
    await engine.dispose()


@pytest_asyncio.fixture
async def stats_client() -> AsyncIterator[httpx.AsyncClient]:
    async for client in make_client(with_data=True):
        yield client


@pytest_asyncio.fixture
async def empty_stats_client() -> AsyncIterator[httpx.AsyncClient]:
    async for client in make_client(with_data=False):
        yield client


@pytest.mark.asyncio
async def test_stats_totals(stats_client: httpx.AsyncClient) -> None:
    response = await stats_client.get('/api/v1/stats/')

    assert response.status_code == 200
    assert response.json()['totals'] == {
        'books': 3,
        'authors': 1,
        'reviews': 3,
        'users': 3,
        'favorites': 4,
    }


@pytest.mark.asyncio
async def test_stats_avg_rating(stats_client: httpx.AsyncClient) -> None:
    response = await stats_client.get('/api/v1/stats/')

    # (5 + 4 + 3) / 3 = 4.0
    assert response.json()['avg_rating'] == 4.0


@pytest.mark.asyncio
async def test_stats_books_by_genre(stats_client: httpx.AsyncClient) -> None:
    response = await stats_client.get('/api/v1/stats/')

    by_genre = [
        (row['genre'], row['books_count'])
        for row in response.json()['books_by_genre']
    ]
    # Сортировка по количеству книг, жанр без книг тоже в списке
    assert by_genre == [('Роман', 3), ('Драма', 1), ('Детектив', 0)]


@pytest.mark.asyncio
async def test_stats_on_empty_database(
    empty_stats_client: httpx.AsyncClient,
) -> None:
    response = await empty_stats_client.get('/api/v1/stats/')

    assert response.status_code == 200
    assert response.json()['totals']['books'] == 0
    assert response.json()['avg_rating'] is None
    assert response.json()['books_by_genre'] == []


@pytest.mark.asyncio
async def test_top_books_by_favorites(stats_client: httpx.AsyncClient) -> None:
    response = await stats_client.get('/api/v1/stats/top-books')

    assert response.status_code == 200
    # Книга C ни разу не добавлена в избранное, поэтому её нет в топе
    assert [
        (book['title'], book['favorites_count']) for book in response.json()
    ] == [('Книга B', 3), ('Книга A', 1)]


@pytest.mark.asyncio
async def test_top_books_respects_limit(
    stats_client: httpx.AsyncClient,
) -> None:
    response = await stats_client.get(
        '/api/v1/stats/top-books', params={'limit': 1}
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]['title'] == 'Книга B'


@pytest.mark.asyncio
@pytest.mark.parametrize('limit', [0, 21, 'abc'])
async def test_top_books_rejects_invalid_limit(
    stats_client: httpx.AsyncClient, limit
) -> None:
    response = await stats_client.get(
        '/api/v1/stats/top-books', params={'limit': limit}
    )

    assert response.status_code == 422
