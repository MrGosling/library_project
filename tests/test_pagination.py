import httpx
import pytest
import pytest_asyncio
from conftest import library_admin
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.core.db import get_async_session
from backend.core.dependencies import get_current_user
from backend.main import app
from backend.models import Author, Base, Book, Category


class SQLiteSession:
    """Адаптер для проверки настоящих SQL-запросов на SQLite без новых зависимостей."""

    def __init__(self, session):
        self.session = session

    async def execute(self, statement):
        return self.session.execute(statement)


@pytest_asyncio.fixture
async def pagination_client():
    engine = create_engine('sqlite:///:memory:')
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        category = Category(name='Классика')
        session.add_all([
            Author(id=1, full_name='Anna', birth_year=1980),
            Author(id=2, full_name='Boris', birth_year=1990),
            Book(id=1, title='Alpha', pub_year=2000, author_id=1,
                 categories=[category]),
            Book(id=2, title='Beta', pub_year=2010, author_id=1,
                 categories=[category]),
            Book(id=3, title='Gamma', pub_year=2020, author_id=2),
        ])
        session.commit()

        async def override_session():
            yield SQLiteSession(session)

        app.dependency_overrides[get_current_user] = library_admin
        app.dependency_overrides[get_async_session] = override_session
        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url='http://test',
            ) as client:
                yield client
        finally:
            app.dependency_overrides.pop(get_current_user, None)
            app.dependency_overrides.pop(get_async_session, None)
    engine.dispose()


@pytest.mark.parametrize('path,total', [('books', 3), ('authors', 2)])
async def test_default_page(pagination_client, path, total):
    response = await pagination_client.get(f'/api/v1/{path}')
    assert response.status_code == 200
    data = response.json()
    assert data['page'] == 1
    assert data['per_page'] == 10
    assert data['total'] == total
    assert data['total_pages'] == 1
    assert len(data['items']) == total


async def test_book_filter_sort_page(pagination_client):
    response = await pagination_client.get('/api/v1/books', params={
        'author_id': 1, 'page': 2, 'per_page': 1,
        'sort_by': 'pub_year', 'sort_order': 'desc',
    })
    assert response.status_code == 200
    data = response.json()
    assert data['total'] == data['total_pages'] == 2
    assert data['items'][0]['title'] == 'Alpha'


async def test_category_filter_count(pagination_client):
    response = await pagination_client.get('/api/v1/books', params={
        'category_id': 1, 'per_page': 1,
    })
    assert response.status_code == 200
    assert response.json()['total'] == 2
    assert response.json()['total_pages'] == 2


async def test_author_sort(pagination_client):
    response = await pagination_client.get('/api/v1/authors', params={
        'page': 1, 'per_page': 1, 'sort_by': 'full_name', 'sort_order': 'desc',
    })
    assert response.status_code == 200
    assert response.json()['items'][0]['full_name'] == 'Boris'


@pytest.mark.parametrize('path', ['books', 'authors'])
@pytest.mark.parametrize('params', [
    {'page': 0}, {'per_page': 0}, {'per_page': 101},
    {'sort_by': 'password'}, {'sort_order': 'invalid'},
])
async def test_invalid_queries(pagination_client, path, params):
    response = await pagination_client.get(f'/api/v1/{path}', params=params)
    assert response.status_code == 422


@pytest.mark.parametrize('path', ['books', 'authors'])
async def test_legacy_frontend_requests(pagination_client, path):
    response = await pagination_client.get(
        f'/api/v1/{path}', params={'limit': 1, 'offset': 1}
    )
    assert response.status_code == 200
    assert isinstance(response.json(), list)
    assert response.json()[0]['id'] == 2


async def test_empty_page(pagination_client):
    response = await pagination_client.get('/api/v1/books', params={
        'page': 10, 'per_page': 2,
    })
    assert response.status_code == 200
    assert response.json() == {
        'items': [], 'total': 3, 'page': 10,
        'per_page': 2, 'total_pages': 2,
    }


async def test_global_conflict_handler(async_client):
    data = {'name': 'Unique category'}
    assert (await async_client.post('/api/v1/categories/', json=data)).status_code == 201
    response = await async_client.post('/api/v1/categories/', json=data)
    assert response.status_code == 409
    assert response.json() == {'detail': 'Category with this name already exists'}
