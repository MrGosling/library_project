from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt

from backend.core.config import settings
from backend.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)


@pytest.fixture
def jwt_settings(monkeypatch):
    monkeypatch.setattr(settings, 'secret_key', 'test-only-secret-' * 4)
    monkeypatch.setattr(settings, 'algorithm', 'HS256')
    monkeypatch.setattr(settings, 'access_token_expire_minutes', 30)
    return settings


def test_hash_and_verify_password():
    password = 'example-password'
    first = hash_password(password)
    second = hash_password(password)
    assert first != password
    assert first != second
    assert verify_password(password, first)
    assert verify_password(password, second)
    assert not verify_password('different-password', first)


def test_create_access_token_default_expiration(jwt_settings):
    data = {'sub': 'reader@example.com', 'role': 'reader'}
    before = datetime.now(timezone.utc).timestamp()
    token = create_access_token(data)
    after = datetime.now(timezone.utc).timestamp()
    payload = jwt.decode(
        token, jwt_settings.secret_key, algorithms=['HS256']
    )
    assert payload['sub'] == data['sub']
    assert payload['role'] == data['role']
    assert before + 1800 - 1 <= payload['exp'] <= after + 1800
    assert data == {'sub': 'reader@example.com', 'role': 'reader'}


@pytest.mark.parametrize('seconds', [0, 300])
def test_create_access_token_custom_expiration(jwt_settings, seconds):
    data = {'sub': '1', 'exp': 1}
    before = datetime.now(timezone.utc).timestamp()
    token = create_access_token(data, timedelta(seconds=seconds))
    after = datetime.now(timezone.utc).timestamp()
    payload = jwt.decode(
        token, jwt_settings.secret_key, algorithms=['HS256'],
        options={'verify_exp': False},
    )
    assert before + seconds - 1 <= payload['exp'] <= after + seconds
    assert data['exp'] == 1


def test_create_access_token_requires_secret(monkeypatch):
    monkeypatch.setattr(settings, 'secret_key', None)
    with pytest.raises(ValueError, match='SECRET_KEY'):
        create_access_token({'sub': '1'})


def test_env_example_does_not_include_jwt_secret():
    from pathlib import Path

    example = Path(__file__).resolve().parents[1] / '.env.example'
    values = [
        line.split('=', 1)[1].strip()
        for line in example.read_text().splitlines()
        if line.startswith('SECRET_KEY=')
    ]
    assert values == ['']
