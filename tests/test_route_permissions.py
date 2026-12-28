import httpx
import pytest
import pytest_asyncio
from fastapi import FastAPI
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.api.routers import main_router
from backend.core.config import settings
from backend.core.db import Base, get_async_session
from backend.core.exceptions import register_exception_handlers
from backend.core.security import create_access_token
from backend.models.author import Author
from backend.models.book import Book
from backend.models.favorite import Favorite
from backend.models.review import Review
from backend.models.user import User, UserRole


@pytest_asyncio.fixture
async def access_client(monkeypatch):
    monkeypatch.setattr(settings, 'secret_key', 'test-only-secret-' * 4)
    engine = create_async_engine('sqlite+aiosqlite:///:memory:')
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with sessions() as session:
        session.add_all(
            [
                User(
                    id=i,
                    username=f'user{i}',
                    email=f'user{i}@example.com',
                    password='unused',
                    role=role,
                    is_active=active,
                )
                for i, role, active in [
                    (1, UserRole.READER, True),
                    (2, UserRole.READER, True),
                    (3, UserRole.ADMIN, True),
                    (4, UserRole.ADMIN, False),
                ]
            ]
        )
        session.add(Author(id=1, full_name='Author'))
        await session.flush()
        session.add(Book(id=1, title='Book', pub_year=2000, author_id=1))
        await session.flush()
        session.add_all(
            [
                Favorite(id=1, user_id=1, book_id=1, is_read=False),
                Favorite(id=2, user_id=2, book_id=1, is_read=False),
                Review(id=1, user_id=1, book_id=1, rating=5),
            ]
        )
        await session.commit()

    async def override_session():
        async with sessions() as session:
            yield session

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(main_router)
    app.dependency_overrides[get_async_session] = override_session
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url='http://test',
            follow_redirects=True,
        ) as client:
            yield client, sessions
    finally:
        await engine.dispose()


def auth(user_id):
    token = create_access_token({'sub': f'user{user_id}@example.com'})
    return {'Authorization': f'Bearer {token}'}


ADMIN_ROUTES = [
    ('GET', '/admin/users'),
    ('POST', '/books'),
    ('PUT', '/books/1'),
    ('PATCH', '/books/1'),
    ('DELETE', '/books/1'),
    ('POST', '/authors'),
    ('PUT', '/authors/1'),
    ('PATCH', '/authors/1'),
    ('DELETE', '/authors/1'),
    ('POST', '/categories/'),
    ('DELETE', '/categories/1'),
    ('POST', '/genres/'),
    ('DELETE', '/genres/1'),
    ('GET', '/stats/'),
    ('GET', '/stats/top-books'),
]
PRIVATE_ROUTES = [
    ('GET', '/favorites/'),
    ('GET', '/favorites/1'),
    ('POST', '/favorites/'),
    ('PATCH', '/favorites/1'),
    ('DELETE', '/favorites/1'),
    ('POST', '/reviews/'),
    ('DELETE', '/reviews/1'),
    ('POST', '/ai/recommendations'),
    ('GET', '/google_books/?query=book'),
    ('POST', '/users/change-password'),
    ('POST', '/users/refresh-token'),
]


@pytest.mark.parametrize(('method', 'path'), ADMIN_ROUTES + PRIVATE_ROUTES)
async def test_protected_routes_reject_anonymous(access_client, method, path):
    client, _ = access_client
    response = await client.request(method, '/api/v1' + path, json={})
    assert response.status_code == 401
    assert response.headers['www-authenticate'] == 'Bearer'


@pytest.mark.parametrize(('method', 'path'), ADMIN_ROUTES)
async def test_admin_routes_reject_reader(access_client, method, path):
    client, _ = access_client
    response = await client.request(
        method,
        '/api/v1' + path,
        json={},
        headers=auth(1),
    )
    assert response.status_code == 403


@pytest.mark.parametrize(
    'path',
    [
        '/books',
        '/books/1',
        '/authors',
        '/authors/1',
        '/categories/',
        '/genres/',
        '/reviews/',
        '/reviews/1',
        '/health/',
    ],
)
async def test_public_read_routes(access_client, path):
    client, _ = access_client
    response = await client.get('/api/v1' + path)
    assert response.status_code == 200


@pytest.mark.parametrize('path', ['/books', '/books/1'])
async def test_reader_can_read_books(access_client, path):
    client, _ = access_client
    response = await client.get('/api/v1' + path, headers=auth(1))
    assert response.status_code == 200


@pytest.mark.parametrize('user_id', [1, 2, 3])
async def test_favorites_list_is_private_even_for_admin(
    access_client, user_id
):
    client, _ = access_client
    response = await client.get('/api/v1/favorites/', headers=auth(user_id))
    assert response.status_code == 200
    expected = [] if user_id == 3 else [user_id]
    assert [item['user_id'] for item in response.json()] == expected


@pytest.mark.parametrize('user_id', [2, 3])
@pytest.mark.parametrize('method', ['GET', 'PATCH', 'DELETE'])
async def test_other_favorite_is_not_accessible(
    access_client, user_id, method
):
    client, sessions = access_client
    response = await client.request(
        method,
        '/api/v1/favorites/1',
        headers=auth(user_id),
        json={'is_read': True} if method == 'PATCH' else None,
    )
    assert response.status_code == 404
    async with sessions() as session:
        favorite = await session.get(Favorite, 1)
        assert favorite is not None
        assert favorite.is_read is False


@pytest.mark.parametrize(
    ('path', 'data'),
    [
        ('/favorites/', {'book_id': 1, 'user_id': 2}),
        ('/reviews/', {'book_id': 1, 'user_id': 2, 'rating': 5}),
    ],
)
async def test_creation_rejects_client_supplied_user_id(
    access_client, path, data
):
    client, _ = access_client
    response = await client.post('/api/v1' + path, json=data, headers=auth(1))
    assert response.status_code == 422


async def test_owner_can_update_and_delete_favorite(access_client):
    client, _ = access_client
    response = await client.patch(
        '/api/v1/favorites/1',
        json={'is_read': True},
        headers=auth(1),
    )
    assert response.status_code == 200
    assert response.json()['is_read'] is True
    response = await client.delete('/api/v1/favorites/1', headers=auth(1))
    assert response.status_code == 204


async def test_reader_can_create_own_favorite_and_review(access_client):
    client, _ = access_client
    await client.delete('/api/v1/favorites/1', headers=auth(1))
    favorite = await client.post(
        '/api/v1/favorites/',
        json={'book_id': 1},
        headers=auth(1),
    )
    assert favorite.status_code == 201
    assert favorite.json()['user_id'] == 1
    review = await client.post(
        '/api/v1/reviews/',
        json={'book_id': 1, 'rating': 4},
        headers=auth(2),
    )
    assert review.status_code == 201
    assert review.json()['user_id'] == 2


@pytest.mark.parametrize(
    ('user_id', 'expected'), [(1, 204), (2, 403), (3, 204)]
)
async def test_review_deletion_by_owner_or_admin(
    access_client, user_id, expected
):
    client, _ = access_client
    response = await client.delete('/api/v1/reviews/1', headers=auth(user_id))
    assert response.status_code == expected


async def test_admin_can_manage_catalog_and_read_stats(access_client):
    client, _ = access_client
    response = await client.post(
        '/api/v1/books',
        json={
            'title': 'New Book',
            'pub_year': 2001,
            'author_id': 1,
        },
        headers=auth(3),
    )
    assert response.status_code == 201
    stats = await client.get('/api/v1/stats/', headers=auth(3))
    assert stats.status_code == 200


@pytest.mark.parametrize('path', ['/admin/users', '/stats/', '/favorites/'])
async def test_disabled_admin_has_no_access(access_client, path):
    client, _ = access_client
    response = await client.get('/api/v1' + path, headers=auth(4))
    assert response.status_code == 403


@pytest.mark.parametrize(
    ('path', 'data'),
    [
        (
            '/users/change-password',
            {
                'username': 'user2',
                'old_password': 'old',
                'new_password': 'new',
            },
        ),
        ('/users/refresh-token', {'token': 'other-user-jwt'}),
    ],
)
async def test_legacy_user_actions_cannot_target_other_user(
    access_client, path, data
):
    client, _ = access_client
    if path == '/users/refresh-token':
        data = {'token': create_access_token({'sub': 'user2@example.com'})}
    response = await client.post('/api/v1' + path, json=data, headers=auth(1))
    assert response.status_code == 403


async def test_reading_reviews_remains_public_after_denied_delete(
    access_client,
):
    client, sessions = access_client
    response = await client.delete('/api/v1/reviews/1', headers=auth(2))
    assert response.status_code == 403
    async with sessions() as session:
        assert (await session.execute(select(Review))).scalar_one().id == 1
    response = await client.get('/api/v1/reviews/1')
    assert response.status_code == 200


async def test_openapi_user_id_is_response_only(access_client):
    client, _ = access_client
    schemas = (await client.get('/openapi.json')).json()['components'][
        'schemas'
    ]
    for name in ['FavoriteCreate', 'ReviewCreate']:
        assert 'user_id' not in schemas[name]['properties']
        assert 'user_id' not in schemas[name].get('required', [])
        assert schemas[name]['additionalProperties'] is False
    for name in ['FavoriteRead', 'ReviewRead']:
        assert 'user_id' in schemas[name]['properties']


@pytest.mark.parametrize('user_id', [1, 2, 3])
async def test_creation_uses_authenticated_database_user(
    access_client, user_id
):
    from sqlalchemy import delete

    client, sessions = access_client
    async with sessions() as session:
        await session.execute(delete(Favorite))
        await session.execute(delete(Review))
        await session.commit()

    # ID и роль из произвольных claims не заменяют пользователя из БД.
    token = create_access_token(
        {
            'sub': f'user{user_id}@example.com',
            'user_id': 999,
            'role': 'admin',
        }
    )
    headers = {'Authorization': f'Bearer {token}'}
    for path, data in [
        ('/favorites/', {'book_id': 1}),
        ('/reviews/', {'book_id': 1, 'rating': 5}),
    ]:
        response = await client.post(
            '/api/v1' + path, json=data, headers=headers
        )
        assert response.status_code == 201
        assert response.json()['user_id'] == user_id

    async with sessions() as session:
        favorite = (await session.execute(select(Favorite))).scalar_one()
        review = (await session.execute(select(Review))).scalar_one()
        assert favorite.user_id == user_id
        assert review.user_id == user_id


@pytest.mark.parametrize('supplied_id', [1, 2])
@pytest.mark.parametrize(
    ('path', 'data'),
    [
        ('/favorites/', {'book_id': 1}),
        ('/reviews/', {'book_id': 1, 'rating': 5}),
    ],
)
async def test_supplied_user_id_does_not_write_records(
    access_client,
    supplied_id,
    path,
    data,
):
    client, sessions = access_client
    response = await client.post(
        '/api/v1' + path,
        json={**data, 'user_id': supplied_id},
        headers=auth(1),
    )
    assert response.status_code == 422
    assert any(
        error['loc'] == ['body', 'user_id']
        for error in response.json()['detail']
    )
    async with sessions() as session:
        assert (
            len((await session.execute(select(Favorite))).scalars().all()) == 2
        )
        assert (
            len((await session.execute(select(Review))).scalars().all()) == 1
        )


async def test_admin_users_list_has_no_passwords(access_client):
    client, _ = access_client
    response = await client.get('/api/v1/admin/users', headers=auth(3))
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert [user['id'] for user in data] == [1, 2, 3, 4]
    for user in data:
        assert 'password' not in user
        assert 'password_hash' not in user
        assert user['email'] == f'user{user["id"]}@example.com'


async def test_admin_users_schema_has_no_pagination(access_client):
    client, _ = access_client
    schema = (await client.get('/openapi.json')).json()
    operation = schema['paths']['/api/v1/admin/users']['get']
    assert operation.get('parameters', []) == []
    response_schema = operation['responses']['200']['content'][
        'application/json'
    ]['schema']
    assert response_schema['type'] == 'array'


async def test_admin_users_list_with_only_admin(access_client):
    from sqlalchemy import delete

    client, sessions = access_client
    async with sessions() as session:
        await session.execute(delete(Favorite))
        await session.execute(delete(Review))
        await session.execute(delete(User).where(User.id != 3))
        await session.commit()
    response = await client.get(
        '/api/v1/admin/users',
        headers=auth(3),
    )
    assert response.status_code == 200
    assert [user['id'] for user in response.json()] == [3]


async def test_guest_catalog_includes_description_and_filters(access_client):
    client, sessions = access_client
    async with sessions() as session:
        book = await session.get(Book, 1)
        book.description = 'Public book description'
        await session.commit()
    listing = await client.get('/api/v1/books?search=Public&per_page=1')
    assert listing.status_code == 200
    assert listing.json()['total'] == 1
    assert (
        listing.json()['items'][0]['description'] == 'Public book description'
    )
    card = await client.get('/api/v1/books/1')
    assert card.status_code == 200
    assert card.json()['description'] == 'Public book description'
    missing = await client.get('/api/v1/books/999')
    assert missing.status_code == 404


@pytest.mark.parametrize('path', ['/books', '/books/1'])
async def test_public_catalog_does_not_require_active_account(
    access_client, path
):
    client, _ = access_client
    # Публичный каталог не проверяет учётную запись даже при переданном JWT.
    response = await client.get('/api/v1' + path, headers=auth(4))
    assert response.status_code == 200
