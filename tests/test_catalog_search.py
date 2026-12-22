from collections.abc import AsyncIterator
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from backend.api.v1.endpoints.authors import router as authors_router
from backend.api.v1.endpoints.books import router as books_router
from backend.core.db import get_async_session
from backend.core.exceptions import register_exception_handlers
from backend.models.author import Author
from backend.models.book import Book, book_category, book_genre
from backend.models.category import Category
from backend.models.genre import Genre


@pytest.fixture
def session():
    engine = create_engine('sqlite://')
    tables = [
        Author.__table__,
        Book.__table__,
        Category.__table__,
        Genre.__table__,
        book_category,
        book_genre,
    ]
    Book.metadata.create_all(engine, tables=tables)
    with Session(engine) as session:
        yield session
    engine.dispose()


@pytest_asyncio.fixture
async def client(session: Session) -> AsyncIterator[AsyncClient]:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(authors_router, prefix='/api/v1/authors')
    app.include_router(books_router, prefix='/api/v1/books')
    async_session = AsyncMock(spec=AsyncSession)
    async_session.execute.side_effect = session.execute

    async def override_session():
        return async_session

    app.dependency_overrides[get_async_session] = override_session
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url='http://test'
    ) as client:
        yield client


@pytest.fixture
def search_client(client: AsyncClient, session: Session) -> AsyncClient:
    session.add_all(
        [
            Author(id=1, full_name='Ada Vale', birth_year=1970),
            Author(full_name='Jane Reed', bio='Born in Vale', birth_year=1970),
            Author(full_name='Alex Vale', birth_year=1980),
            Author(full_name='Sam West', birth_year=1970),
        ]
    )
    for title, description, year in [
        ('Orbit Atlas', None, 2000),
        ('Navigator', 'Earth orbit', 2010),
        ('Orbit History', None, 1999),
        ('Orbit Almanac', None, 2011),
        ('Archive', None, 2005),
    ]:
        session.add(
            Book(
                title=title,
                description=description,
                pub_year=year,
                author_id=1,
            )
        )
    session.commit()

    return client


async def test_book_search_with_year_range(search_client: AsyncClient):
    response = await search_client.get(
        '/api/v1/books',
        params=dict(search=' ORBIT ', pub_year_from=2000, pub_year_to=2010),
    )
    assert response.status_code == 200
    assert [book['title'] for book in response.json()['items']] == [
        'Orbit Atlas',
        'Navigator',
    ]


async def test_author_search_with_birth_year(search_client: AsyncClient):
    response = await search_client.get(
        '/api/v1/authors', params=dict(search=' VALE ', birth_year=1970)
    )
    assert response.status_code == 200
    assert [author['full_name'] for author in response.json()['items']] == [
        'Ada Vale',
        'Jane Reed',
    ]


@pytest.fixture
def catalog_client(client: AsyncClient, session: Session) -> AsyncClient:
    alice = Author(
        id=1,
        full_name='Alice Smith',
        birth_year=1980,
        bio='Science fiction writer',
    )
    bob = Author(id=2, full_name='Bob Writer', birth_year=1970)
    cara = Author(id=3, full_name='Cara Jones', birth_year=1990)
    category = Category(id=1, name='Fiction')
    genre = Genre(id=1, name='Fantasy')
    session.add_all([alice, bob, cara])
    for book_id, title, year in [
        (1, 'Magic World', 1990),
        (2, 'Magic World Atlas', 2010),
        (3, 'Hidden Spells', 2000),
    ]:
        session.add(
            Book(
                id=book_id,
                title=title,
                pub_year=year,
                description='A guide to magic',
                author=alice,
                categories=[category],
                genres=[genre],
            )
        )
    session.add(Book(id=4, title='Modern Magic', pub_year=2020, author=bob))
    session.commit()
    return client


@pytest.mark.asyncio
@pytest.mark.parametrize(
    'params, expected_ids',
    [
        ({'title': 'Magic World'}, [1]),
        ({'author_id': 1}, [1, 2, 3]),
        ({'category_id': 1}, [1, 2, 3]),
        ({'genre_id': 1}, [1, 2, 3]),
        ({'pub_year': 2000}, [3]),
        ({'pub_year_from': 1990, 'pub_year_to': 2000}, [1, 3]),
        ({'search': 'MAGIC'}, [1, 2, 3, 4]),
        ({'sort_by': 'pub_year', 'sort_order': 'desc'}, [4, 2, 3, 1]),
        ({'limit': 2, 'offset': 1}, [2, 3]),
    ],
)
async def test_book_filters(catalog_client, params, expected_ids):
    response = await catalog_client.get(
        '/api/v1/books', params={'limit': 20, **params}
    )
    assert response.status_code == 200
    assert [book['id'] for book in response.json()] == expected_ids


@pytest.mark.asyncio
@pytest.mark.parametrize(
    'pagination', [{'limit': 1, 'offset': 1}, {'page': 2, 'per_page': 1}]
)
async def test_books_combined(catalog_client, pagination):
    response = await catalog_client.get(
        '/api/v1/books',
        params={
            'author_id': 1,
            'category_id': 1,
            'genre_id': 1,
            'pub_year_from': 1990,
            'pub_year_to': 2010,
            'search': 'magic',
            'sort_by': 'pub_year',
            'sort_order': 'desc',
            **pagination,
        },
    )
    assert response.status_code == 200
    data = response.json()
    if 'page' in pagination:
        assert data['total'] == data['total_pages'] == 3
        data = data['items']
    assert [book['id'] for book in data] == [3]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    'params, expected_ids',
    [
        ({'full_name': 'Alice Smith'}, [1]),
        ({'birth_year': 1980}, [1]),
        ({'birth_year_from': 1970, 'birth_year_to': 1980}, [1, 2]),
        ({'book_id': 4}, [2]),
        ({'search': 'WRITER'}, [1, 2]),
        ({'sort_by': 'birth_year', 'sort_order': 'asc'}, [2, 1, 3]),
        ({'limit': 1, 'offset': 1}, [2]),
    ],
)
async def test_author_filters(catalog_client, params, expected_ids):
    response = await catalog_client.get(
        '/api/v1/authors', params={'limit': 20, **params}
    )
    assert response.status_code == 200
    assert [author['id'] for author in response.json()] == expected_ids


@pytest.mark.asyncio
@pytest.mark.parametrize(
    'pagination', [{'limit': 1, 'offset': 1}, {'page': 2, 'per_page': 1}]
)
async def test_authors_combined(catalog_client, pagination):
    response = await catalog_client.get(
        '/api/v1/authors',
        params={
            'birth_year_from': 1970,
            'birth_year_to': 1980,
            'search': 'writer',
            'sort_by': 'birth_year',
            'sort_order': 'asc',
            **pagination,
        },
    )
    assert response.status_code == 200
    data = response.json()
    if 'page' in pagination:
        assert data['total'] == data['total_pages'] == 2
        data = data['items']
    assert [author['id'] for author in data] == [1]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    'endpoint, params',
    [
        ('books', {'pub_year_from': 2020, 'pub_year_to': 1900}),
        ('authors', {'birth_year_from': 2000, 'birth_year_to': 1900}),
        ('books', {'sort_by': 'unknown'}),
        ('authors', {'sort_order': 'unknown'}),
        ('books', {'limit': 0}),
        ('authors', {'offset': -1}),
    ],
)
async def test_invalid_parameters(catalog_client, endpoint, params):
    response = await catalog_client.get(f'/api/v1/{endpoint}', params=params)
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_book_filter_by_multiple_genres(catalog_client, session: Session):
    adventure = Genre(id=2, name='Adventure')
    book_without_genre = session.get(Book, 4)
    assert book_without_genre is not None
    book_without_genre.genres = [adventure]
    session.add(adventure)
    session.commit()

    response = await catalog_client.get(
        '/api/v1/books',
        params=[
            ('limit', '20'),
            ('genre_ids', '1'),
            ('genre_ids', '2'),
        ],
    )

    assert response.status_code == 200
    assert [book['id'] for book in response.json()] == [1, 2, 3, 4]
