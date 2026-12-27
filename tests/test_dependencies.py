from datetime import timedelta
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from jose import jwt

from backend.core.config import settings
from backend.core.db import get_async_session
from backend.core.dependencies import get_current_user, require_role
from backend.core.security import create_access_token
from backend.core.exceptions import register_exception_handlers
from backend.models.user import User, UserRole


@pytest.fixture
def auth_context(monkeypatch):
    monkeypatch.setattr(settings, 'secret_key', 'test-only-secret-' * 4)
    monkeypatch.setattr(settings, 'algorithm', 'HS256')
    user = User(
        id=1, username='reader', email='reader@example.com',
        password='unused', role=UserRole.READER, is_active=True,
    )
    result = Mock()
    result.scalar_one_or_none.return_value = user
    session = AsyncMock()
    session.execute.return_value = result

    async def override_session():
        yield session

    app = FastAPI()
    register_exception_handlers(app)
    app.dependency_overrides[get_async_session] = override_session

    @app.get('/profile')
    async def profile(current: User = Depends(get_current_user)):
        return {'email': current.email}

    @app.get('/reader')
    async def reader(current: User = Depends(require_role(UserRole.READER))):
        return {'id': current.id}

    @app.get('/admin')
    async def admin(current: User = Depends(require_role(UserRole.ADMIN))):
        return {'id': current.id}

    with TestClient(app) as client:
        yield client, user, session, result


def bearer(**claims):
    data = {'sub': 'reader@example.com', **claims}
    return {'Authorization': f'Bearer {create_access_token(data)}'}


def test_current_user_loaded_by_email(auth_context):
    client, user, session, _ = auth_context
    response = client.get('/profile', headers=bearer())
    assert response.status_code == 200
    assert response.json() == {'email': user.email}
    statement = session.execute.call_args.args[0]
    assert statement.compile().params == {'email_1': user.email}


@pytest.mark.parametrize('headers', [
    {}, {'Authorization': 'Basic credentials'},
    {'Authorization': 'Bearer invalid-token'},
])
def test_missing_or_invalid_credentials(auth_context, headers):
    client, _, session, _ = auth_context
    response = client.get('/profile', headers=headers)
    assert response.status_code == 401
    assert response.headers['www-authenticate'] == 'Bearer'
    session.execute.assert_not_called()


@pytest.mark.parametrize('claims', [{}, {'sub': ''}, {'sub': 123}])
def test_missing_or_invalid_subject(auth_context, claims):
    client, _, session, _ = auth_context
    token = create_access_token(claims)
    response = client.get('/profile', headers={
        'Authorization': f'Bearer {token}',
    })
    assert response.status_code == 401
    session.execute.assert_not_called()


def test_expired_token(auth_context):
    client, _, session, _ = auth_context
    token = create_access_token(
        {'sub': 'reader@example.com'}, timedelta(minutes=-1),
    )
    response = client.get('/profile', headers={
        'Authorization': f'Bearer {token}',
    })
    assert response.status_code == 401
    session.execute.assert_not_called()


def test_expiration_is_required(auth_context):
    client, _, session, _ = auth_context
    token = jwt.encode(
        {'sub': 'reader@example.com'}, settings.secret_key,
        algorithm=settings.algorithm,
    )
    response = client.get('/profile', headers={
        'Authorization': f'Bearer {token}',
    })
    assert response.status_code == 401
    session.execute.assert_not_called()


def test_unknown_user(auth_context):
    client, _, _, result = auth_context
    result.scalar_one_or_none.return_value = None
    response = client.get('/profile', headers=bearer())
    assert response.status_code == 401
    assert response.headers['www-authenticate'] == 'Bearer'


@pytest.mark.parametrize('path', ['/profile', '/reader', '/admin'])
def test_disabled_user(auth_context, path):
    client, user, _, _ = auth_context
    user.is_active = False
    response = client.get(path, headers=bearer())
    assert response.status_code == 403
    assert response.json()['detail'] == 'Account is disabled'


@pytest.mark.parametrize(('role', 'path', 'expected'), [
    (UserRole.READER, '/reader', 200),
    (UserRole.READER, '/admin', 403),
    (UserRole.ADMIN, '/reader', 200),
    (UserRole.ADMIN, '/admin', 200),
    ('unknown', '/reader', 403),
])
def test_role_hierarchy_uses_database_role(auth_context, role, path, expected):
    client, user, _, _ = auth_context
    user.role = role
    # Заявленная в токене роль не заменяет актуальную роль из БД.
    response = client.get(path, headers=bearer(role='admin'))
    assert response.status_code == expected


def test_missing_secret(auth_context, monkeypatch):
    client, _, session, _ = auth_context
    headers = bearer()
    monkeypatch.setattr(settings, 'secret_key', None)
    response = client.get('/profile', headers=headers)
    assert response.status_code == 503
    session.execute.assert_not_called()


def test_unknown_required_role_is_configuration_error():
    with pytest.raises(ValueError):
        require_role('unknown')
