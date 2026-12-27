from datetime import datetime, timedelta, timezone

import httpx
import pytest
import pytest_asyncio
from fastapi import FastAPI
from jose import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import (
    async_sessionmaker,
    create_async_engine,
)

from backend.api.routers import main_router
from backend.core.config import settings
from backend.core.db import get_async_session
from backend.core.exceptions import register_exception_handlers
from backend.core.security import create_access_token, verify_password
from backend.models.user import User, UserRole


@pytest_asyncio.fixture
async def auth_client(monkeypatch):
    monkeypatch.setattr(settings, 'secret_key', 'test-only-secret-' * 4)
    engine = create_async_engine('sqlite+aiosqlite:///:memory:')
    async with engine.begin() as connection:
        await connection.run_sync(User.__table__.create)
    sessions = async_sessionmaker(engine, expire_on_commit=False)

    async def override_session():
        async with sessions() as session:
            yield session

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(main_router)
    app.dependency_overrides[get_async_session] = override_session
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url='http://test',
        ) as client:
            yield client, sessions, app
    finally:
        await engine.dispose()


REGISTER_DATA = {
    'username': 'newreader', 'email': 'reader@example.com',
    'password': 'password123', 'first_name': 'Test',
}
LOGIN_DATA = {'email': 'reader@example.com', 'password': 'password123'}


async def register_and_login(client):
    registered = await client.post('/api/v1/auth/register', json=REGISTER_DATA)
    assert registered.status_code == 201
    return await client.post('/api/v1/auth/login', json=LOGIN_DATA)


def assert_no_password(data):
    assert 'password' not in data
    assert 'password_hash' not in data


async def test_register_login_me_round_trip(auth_client):
    client, sessions, _ = auth_client
    response = await register_and_login(client)
    assert response.status_code == 200
    body = response.json()
    assert body['token_type'] == 'bearer'
    assert_no_password(body['user'])
    assert body['user']['role'] == 'reader'
    assert body['user']['is_active'] is True
    payload = jwt.decode(
        body['access_token'], settings.secret_key, algorithms=['HS256'],
    )
    assert payload['sub'] == REGISTER_DATA['email']
    assert payload['role'] == 'reader'
    assert payload['exp'] > datetime.now(timezone.utc).timestamp()

    async with sessions() as session:
        user = (await session.execute(select(User))).scalar_one()
        assert user.password != REGISTER_DATA['password']
        assert verify_password(REGISTER_DATA['password'], user.password)

    me = await client.get('/api/v1/auth/me', headers={
        'Authorization': f"Bearer {body['access_token']}",
    })
    assert me.status_code == 200
    assert me.json() == body['user']
    assert_no_password(me.json())


@pytest.mark.parametrize('field', ['username', 'email'])
async def test_duplicate_registration(auth_client, field):
    client, _, _ = auth_client
    await client.post('/api/v1/auth/register', json=REGISTER_DATA)
    duplicate = {
        **REGISTER_DATA, 'username': 'other', 'email': 'other@example.com',
        field: REGISTER_DATA[field],
    }
    response = await client.post('/api/v1/auth/register', json=duplicate)
    assert response.status_code == 409


async def test_registration_cannot_assign_privileges(auth_client):
    client, _, _ = auth_client
    response = await client.post('/api/v1/auth/register', json={
        **REGISTER_DATA, 'role': 'admin', 'is_superuser': True,
        'is_active': False,
    })
    assert response.status_code == 201
    data = response.json()
    assert data['role'] == 'reader'
    assert data['is_superuser'] is False
    assert data['is_active'] is True
    assert_no_password(data)


@pytest.mark.parametrize('data', [
    {'email': 'unknown@example.com', 'password': 'password123'},
    {'email': 'reader@example.com', 'password': 'wrong-password'},
])
async def test_invalid_login_has_uniform_error(auth_client, data):
    client, _, _ = auth_client
    await client.post('/api/v1/auth/register', json=REGISTER_DATA)
    response = await client.post('/api/v1/auth/login', json=data)
    assert response.status_code == 401
    assert response.json() == {'detail': 'Incorrect email or password'}
    assert response.headers['www-authenticate'] == 'Bearer'


async def test_disabled_account_cannot_login_or_use_existing_token(auth_client):
    client, sessions, _ = auth_client
    response = await register_and_login(client)
    token = response.json()['access_token']
    async with sessions() as session:
        user = (await session.execute(select(User))).scalar_one()
        user.is_active = False
        await session.commit()
    login = await client.post('/api/v1/auth/login', json=LOGIN_DATA)
    assert login.status_code == 403
    me = await client.get('/api/v1/auth/me', headers={
        'Authorization': f'Bearer {token}',
    })
    assert me.status_code == 403


@pytest.mark.parametrize('token_kind', ['missing', 'invalid', 'expired'])
async def test_me_requires_valid_token(auth_client, token_kind):
    client, _, _ = auth_client
    headers = {}
    if token_kind == 'invalid':
        headers = {'Authorization': 'Bearer invalid-token'}
    elif token_kind == 'expired':
        token = create_access_token(
            {'sub': REGISTER_DATA['email']}, timedelta(minutes=-1),
        )
        headers = {'Authorization': f'Bearer {token}'}
    response = await client.get('/api/v1/auth/me', headers=headers)
    assert response.status_code == 401
    assert response.headers['www-authenticate'] == 'Bearer'


async def test_me_returns_current_database_profile(auth_client):
    client, sessions, _ = auth_client
    login = await register_and_login(client)
    async with sessions() as session:
        user = (await session.execute(select(User))).scalar_one()
        user.first_name = 'Updated'
        user.role = UserRole.ADMIN
        await session.commit()
    response = await client.get('/api/v1/auth/me', headers={
        'Authorization': f"Bearer {login.json()['access_token']}",
    })
    assert response.status_code == 200
    assert response.json()['first_name'] == 'Updated'
    assert response.json()['role'] == 'admin'


async def test_login_without_secret(auth_client, monkeypatch):
    client, _, _ = auth_client
    await client.post('/api/v1/auth/register', json=REGISTER_DATA)
    monkeypatch.setattr(settings, 'secret_key', None)
    response = await client.post('/api/v1/auth/login', json=LOGIN_DATA)
    assert response.status_code == 503


@pytest.mark.parametrize(('path', 'data'), [
    ('/register', {'email': 'invalid', 'password': 'password123'}),
    ('/login', {'email': 'invalid', 'password': 'password123'}),
    ('/login', {'email': 'reader@example.com'}),
])
async def test_validation_errors(auth_client, path, data):
    client, _, _ = auth_client
    response = await client.post('/api/v1/auth' + path, json=data)
    assert response.status_code == 422


async def test_swagger_uses_oauth2_password_flow(auth_client):
    client, _, _ = auth_client
    schema = (await client.get('/openapi.json')).json()
    scheme = schema['components']['securitySchemes']['OAuth2PasswordBearer']
    assert scheme['type'] == 'oauth2'
    assert scheme['flows']['password']['tokenUrl'] == '/api/v1/auth/token'
    assert schema['paths']['/api/v1/auth/me']['get']['security'] == [
        {'OAuth2PasswordBearer': []}
    ]
    token_operation = schema['paths']['/api/v1/auth/token']['post']
    assert not token_operation.get('security')
    assert (
            'application/x-www-form-urlencoded'
            in token_operation['requestBody']['content']
    )
    assert '/api/v1/auth/register' in schema['paths']
    assert '/api/v1/auth/login' in schema['paths']
    assert '/api/v1/auth/me' in schema['paths']


async def test_legacy_username_login_issues_usable_jwt(auth_client):
    client, _, _ = auth_client
    await client.post('/api/v1/auth/register', json=REGISTER_DATA)
    response = await client.post(
        '/api/v1/users/login',
        json={
            'username': REGISTER_DATA['username'],
            'password': REGISTER_DATA['password'],
        },
    )
    assert response.status_code == 200
    token = response.json()['access_token']
    claims = jwt.decode(token, settings.secret_key, algorithms=['HS256'])
    assert claims['sub'] == REGISTER_DATA['email']
    assert 'exp' in claims
    me = await client.get(
        '/api/v1/auth/me',
        headers={
            'Authorization': f'Bearer {token}',
        },
    )
    assert me.status_code == 200
    assert me.json()['username'] == REGISTER_DATA['username']


async def test_legacy_login_checks_disabled_account(auth_client):
    client, sessions, _ = auth_client
    await client.post('/api/v1/auth/register', json=REGISTER_DATA)
    async with sessions() as session:
        user = (await session.execute(select(User))).scalar_one()
        user.is_active = False
        await session.commit()
    response = await client.post(
        '/api/v1/users/login',
        json={
            'username': REGISTER_DATA['username'],
            'password': REGISTER_DATA['password'],
        },
    )
    assert response.status_code == 403


async def test_legacy_login_requires_secret(auth_client, monkeypatch):
    client, _, _ = auth_client
    await client.post('/api/v1/auth/register', json=REGISTER_DATA)
    monkeypatch.setattr(settings, 'secret_key', None)
    response = await client.post(
        '/api/v1/users/login',
        json={
            'username': REGISTER_DATA['username'],
            'password': REGISTER_DATA['password'],
        },
    )
    assert response.status_code == 503


async def test_renewal_returns_usable_jwt_with_later_expiration(auth_client):
    client, _, _ = auth_client
    await client.post('/api/v1/auth/register', json=REGISTER_DATA)
    token = create_access_token(
        {'sub': REGISTER_DATA['email']},
        timedelta(minutes=1),
    )
    response = await client.post(
        '/api/v1/users/refresh-token',
        json={'token': token},
        headers={'Authorization': f'Bearer {token}'},
    )
    assert response.status_code == 200
    renewed = response.json()['access_token']
    old_claims = jwt.decode(token, settings.secret_key, algorithms=['HS256'])
    new_claims = jwt.decode(renewed, settings.secret_key, algorithms=['HS256'])
    assert new_claims['sub'] == old_claims['sub']
    assert new_claims['exp'] > old_claims['exp']
    me = await client.get(
        '/api/v1/auth/me',
        headers={
            'Authorization': f'Bearer {renewed}',
        },
    )
    assert me.status_code == 200


@pytest.mark.parametrize('kind', ['stub', 'invalid', 'expired'])
async def test_renewal_rejects_invalid_body_token(auth_client, kind):
    client, _, _ = auth_client
    login = await register_and_login(client)
    bearer = login.json()['access_token']
    token = {'stub': 'token_1', 'invalid': 'invalid-token'}.get(kind)
    if kind == 'expired':
        token = create_access_token(
            {'sub': REGISTER_DATA['email']},
            timedelta(minutes=-1),
        )
    response = await client.post(
        '/api/v1/users/refresh-token',
        json={'token': token},
        headers={'Authorization': f'Bearer {bearer}'},
    )
    assert response.status_code == 401
    assert response.headers['www-authenticate'] == 'Bearer'


async def test_renewal_requires_valid_authorization_header(auth_client):
    client, _, _ = auth_client
    login = await register_and_login(client)
    response = await client.post(
        '/api/v1/users/refresh-token',
        json={
            'token': login.json()['access_token'],
        },
    )
    assert response.status_code == 401
    assert response.headers['www-authenticate'] == 'Bearer'


async def test_oauth2_form_login_and_protected_requests(auth_client):
    client, _, _ = auth_client
    await client.post('/api/v1/auth/register', json=REGISTER_DATA)
    response = await client.post(
        '/api/v1/auth/token',
        data={
            'username': REGISTER_DATA['username'],
            'password': REGISTER_DATA['password'],
            'grant_type': 'password',
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body['token_type'] == 'bearer'
    claims = jwt.decode(
        body['access_token'],
        settings.secret_key,
        algorithms=['HS256'],
    )
    assert claims['sub'] == REGISTER_DATA['email']
    assert 'exp' in claims
    headers = {'Authorization': f'Bearer {body["access_token"]}'}
    profile = await client.get('/api/v1/auth/me', headers=headers)
    assert profile.status_code == 200
    assert profile.json()['username'] == REGISTER_DATA['username']
    assert_no_password(profile.json())
    admin = await client.get('/api/v1/admin/users', headers=headers)
    assert admin.status_code == 403


@pytest.mark.parametrize(
    'credentials',
    [
        {'username': 'unknown', 'password': 'password123'},
        {'username': REGISTER_DATA['username'], 'password': 'wrong-password'},
    ],
)
async def test_oauth2_form_rejects_invalid_credentials(
    auth_client, credentials
):
    client, _, _ = auth_client
    await client.post('/api/v1/auth/register', json=REGISTER_DATA)
    response = await client.post('/api/v1/auth/token', data=credentials)
    assert response.status_code == 401
    assert response.headers['www-authenticate'] == 'Bearer'
    assert response.json()['detail'] == 'Invalid username or password'


async def test_oauth2_form_rejects_disabled_user(auth_client):
    client, sessions, _ = auth_client
    await client.post('/api/v1/auth/register', json=REGISTER_DATA)
    async with sessions() as session:
        user = (await session.execute(select(User))).scalar_one()
        user.is_active = False
        await session.commit()
    response = await client.post(
        '/api/v1/auth/token',
        data={
            'username': REGISTER_DATA['username'],
            'password': REGISTER_DATA['password'],
        },
    )
    assert response.status_code == 403


async def test_oauth2_form_requires_configured_secret(
    auth_client, monkeypatch
):
    client, _, _ = auth_client
    await client.post('/api/v1/auth/register', json=REGISTER_DATA)
    monkeypatch.setattr(settings, 'secret_key', None)
    response = await client.post(
        '/api/v1/auth/token',
        data={
            'username': REGISTER_DATA['username'],
            'password': REGISTER_DATA['password'],
        },
    )
    assert response.status_code == 503


@pytest.mark.parametrize(
    'data',
    [
        {},
        {'username': 'reader'},
        {'password': 'password123'},
    ],
)
async def test_oauth2_form_requires_username_and_password(auth_client, data):
    client, _, _ = auth_client
    response = await client.post('/api/v1/auth/token', data=data)
    assert response.status_code == 422


async def test_oauth2_admin_can_access_user_list(auth_client):
    client, sessions, _ = auth_client
    await client.post('/api/v1/auth/register', json=REGISTER_DATA)
    async with sessions() as session:
        user = (await session.execute(select(User))).scalar_one()
        user.role = UserRole.ADMIN
        await session.commit()
    login = await client.post(
        '/api/v1/auth/token',
        data={
            'username': REGISTER_DATA['username'],
            'password': REGISTER_DATA['password'],
        },
    )
    assert login.status_code == 200
    response = await client.get(
        '/api/v1/admin/users',
        headers={
            'Authorization': f'Bearer {login.json()["access_token"]}',
        },
    )
    assert response.status_code == 200
    for user in response.json():
        assert_no_password(user)
