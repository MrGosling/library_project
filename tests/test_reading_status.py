"""Тесты бизнес-операции «смена статуса чтения».

Блокировка, транзакции и каскад проверяются только на настоящей базе,
поэтому здесь SQLite в памяти, а не фейковая сессия.
"""

import logging
from collections.abc import AsyncIterator

import httpx
import pytest
import pytest_asyncio
from fastapi import BackgroundTasks, FastAPI
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm.exc import StaleDataError
from sqlalchemy.pool import StaticPool

import backend.models  # noqa: F401 — регистрируем все модели в Base.metadata
from backend.api.v1.endpoints.favorites import router as favorites_router
from backend.core.config import settings
from backend.core.db import Base, get_async_session
from backend.core.exceptions import (
    ConflictError,
    InvalidStatusTransitionError,
    NotFoundError,
    register_exception_handlers,
)
from backend.core.security import create_access_token
from backend.models.author import Author
from backend.models.book import Book
from backend.models.favorite import Favorite, ReadingStatus
from backend.models.reading_history import ReadingHistory
from backend.models.user import User
from backend.services import notifications
from backend.services.reading_status import (
    ALLOWED_TRANSITIONS,
    change_reading_status,
    validate_transition,
)

S = ReadingStatus
OWNER_ID = 1
STRANGER_ID = 2
EMAILS = {OWNER_ID: 'o@example.com', STRANGER_ID: 'x@example.com'}
FAVORITE_ID = 1
BOOK_ID = 1


@pytest_asyncio.fixture
async def session_factory() -> AsyncIterator[async_sessionmaker]:
    engine = create_async_engine(
        'sqlite+aiosqlite://',
        connect_args={'check_same_thread': False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        author = Author(full_name='Тестовый автор', birth_year=1900)
        session.add(author)
        await session.flush()
        session.add_all(
            [
                Book(title='Книга', pub_year=2000, author_id=author.id),
                User(username='owner', email='o@example.com', password='x'),
                User(username='other', email='x@example.com', password='x'),
            ]
        )
        await session.flush()
        session.add(Favorite(user_id=OWNER_ID, book_id=BOOK_ID))
        await session.commit()

    yield factory
    await engine.dispose()


@pytest_asyncio.fixture
async def session(session_factory) -> AsyncIterator[AsyncSession]:
    async with session_factory() as session:
        yield session


async def history_count(session: AsyncSession) -> int:
    return await session.scalar(select(func.count(ReadingHistory.id)))


async def read_count(session: AsyncSession) -> int:
    return await session.scalar(
        select(Book.read_count).where(Book.id == BOOK_ID)
    )


ALLOWED = [
    (current, new)
    for current, targets in ALLOWED_TRANSITIONS.items()
    for new in targets
]
FORBIDDEN = [
    (current, new)
    for current in S
    for new in S
    if new != current and new not in ALLOWED_TRANSITIONS[current]
]


@pytest.mark.parametrize(('current', 'new'), ALLOWED)
def test_allowed_transitions_pass(current, new) -> None:
    validate_transition(current, new)


@pytest.mark.parametrize(('current', 'new'), FORBIDDEN)
def test_forbidden_transitions_raise(current, new) -> None:
    with pytest.raises(InvalidStatusTransitionError):
        validate_transition(current, new)


@pytest.mark.parametrize('status', list(S))
def test_same_status_is_forbidden(status) -> None:
    with pytest.raises(InvalidStatusTransitionError, match='уже'):
        validate_transition(status, status)


def test_cannot_unread_book() -> None:
    assert (S.READ, S.WANT) in FORBIDDEN


@pytest.mark.asyncio
async def test_change_status_updates_favorite_and_history(session) -> None:
    favorite = await change_reading_status(
        session, FAVORITE_ID, OWNER_ID, S.READING
    )

    assert favorite.status == S.READING
    assert favorite.is_read is False
    assert favorite.version_id == 2
    history = (await session.scalars(select(ReadingHistory))).all()
    assert [(h.from_status, h.to_status) for h in history] == [
        (S.WANT, S.READING)
    ]
    assert history[0].user_id == OWNER_ID
    assert history[0].book_id == BOOK_ID
    assert await read_count(session) == 0


@pytest.mark.asyncio
async def test_finishing_book_updates_three_tables(session) -> None:
    await change_reading_status(session, FAVORITE_ID, OWNER_ID, S.READING)
    favorite = await change_reading_status(
        session, FAVORITE_ID, OWNER_ID, S.READ
    )

    assert favorite.status == S.READ
    assert favorite.is_read is True
    assert await history_count(session) == 2
    assert await read_count(session) == 1


@pytest.mark.asyncio
async def test_rereading_counts_second_read(session) -> None:
    for status in (S.READ, S.READING, S.READ):
        await change_reading_status(session, FAVORITE_ID, OWNER_ID, status)

    assert await read_count(session) == 2
    assert await history_count(session) == 3


@pytest.mark.asyncio
async def test_optimistic_lock_rejects_stale_update(session_factory) -> None:
    async with session_factory() as first, session_factory() as second:
        # Оба запроса прочитали запись с version_id = 1.
        stale = await second.get(Favorite, FAVORITE_ID)
        assert stale.version_id == 1

        await change_reading_status(first, FAVORITE_ID, OWNER_ID, S.READ)

        stale.status = S.ABANDONED
        with pytest.raises(StaleDataError):
            await second.commit()


@pytest.mark.asyncio
async def test_forbidden_transition_changes_nothing(session) -> None:
    await change_reading_status(session, FAVORITE_ID, OWNER_ID, S.READ)

    with pytest.raises(InvalidStatusTransitionError):
        await change_reading_status(session, FAVORITE_ID, OWNER_ID, S.WANT)

    favorite = await session.get(Favorite, FAVORITE_ID)
    assert favorite.status == S.READ
    assert await history_count(session) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ('favorite_id', 'user_id'),
    [(999, OWNER_ID), (FAVORITE_ID, STRANGER_ID)],
)
async def test_missing_or_foreign_favorite_is_not_found(
    session, favorite_id, user_id
) -> None:
    with pytest.raises(NotFoundError):
        await change_reading_status(session, favorite_id, user_id, S.READ)

    assert await history_count(session) == 0


@pytest.mark.asyncio
async def test_failure_inside_transaction_rolls_back_everything(
    session, session_factory, monkeypatch
) -> None:
    async def broken_commit() -> None:
        await session.flush()
        raise RuntimeError('база упала на commit')

    monkeypatch.setattr(session, 'commit', broken_commit)

    with pytest.raises(RuntimeError):
        await change_reading_status(session, FAVORITE_ID, OWNER_ID, S.READ)

    async with session_factory() as check:
        favorite = await check.get(Favorite, FAVORITE_ID)
        assert favorite.status == S.WANT
        assert favorite.is_read is False
        assert await history_count(check) == 0
        assert await read_count(check) == 0


def auth(user_id: int) -> dict[str, str]:
    token = create_access_token({'sub': EMAILS[user_id]})
    return {'Authorization': f'Bearer {token}'}


@pytest_asyncio.fixture
async def client(
    session_factory, monkeypatch
) -> AsyncIterator[httpx.AsyncClient]:
    """Клиент с токеном владельца записи."""
    monkeypatch.setattr(settings, 'secret_key', 'test-only-secret-' * 4)
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(favorites_router, prefix='/api/v1/favorites')

    async def override() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_async_session] = override
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport, base_url='http://test', headers=auth(OWNER_ID)
    ) as client:
        yield client


async def patch_status(client, status: str, user_id: int = OWNER_ID):
    return await client.patch(
        f'/api/v1/favorites/{FAVORITE_ID}/status',
        json={'status': status},
        headers=auth(user_id),
    )


@pytest.mark.asyncio
async def test_api_change_status_and_history(client) -> None:
    response = await patch_status(client, 'reading')
    assert response.status_code == 200
    assert response.json()['status'] == 'reading'
    assert response.json()['is_read'] is False

    response = await patch_status(client, 'read')
    assert response.json()['is_read'] is True

    history = await client.get(f'/api/v1/favorites/{FAVORITE_ID}/history')
    assert history.status_code == 200
    assert [(h['from_status'], h['to_status']) for h in history.json()] == [
        ('want', 'reading'),
        ('reading', 'read'),
    ]


@pytest.mark.asyncio
async def test_api_forbidden_transition_returns_422(client) -> None:
    await patch_status(client, 'read')

    response = await patch_status(client, 'want')

    assert response.status_code == 422
    assert response.json() == {
        'detail': 'Нельзя сменить статус «read» на «want»'
    }


@pytest.mark.asyncio
async def test_api_foreign_favorite_returns_404(client) -> None:
    response = await patch_status(client, 'reading', user_id=STRANGER_ID)

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_api_history_is_private(client) -> None:
    await patch_status(client, 'reading')

    response = await client.get(
        f'/api/v1/favorites/{FAVORITE_ID}/history', headers=auth(STRANGER_ID)
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_api_requires_token(client) -> None:
    del client.headers['Authorization']
    url = f'/api/v1/favorites/{FAVORITE_ID}'

    change = await client.patch(f'{url}/status', json={'status': 'read'})
    history = await client.get(f'{url}/history')

    assert change.status_code == 401
    assert history.status_code == 401


@pytest.mark.asyncio
async def test_api_rejects_user_id_in_body(client) -> None:
    response = await client.patch(
        f'/api/v1/favorites/{FAVORITE_ID}/status',
        json={'status': 'read', 'user_id': STRANGER_ID},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_api_unknown_status_returns_422(client) -> None:
    response = await patch_status(client, 'finished')

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_api_old_is_read_patch_uses_same_rules(client) -> None:
    response = await client.patch(
        f'/api/v1/favorites/{FAVORITE_ID}', json={'is_read': True}
    )
    assert response.status_code == 200
    assert response.json()['status'] == 'read'

    response = await client.patch(
        f'/api/v1/favorites/{FAVORITE_ID}', json={'is_read': False}
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_api_create_favorite_sets_status(client) -> None:
    response = await client.post(
        '/api/v1/favorites/',
        json={'book_id': BOOK_ID, 'is_read': True},
        headers=auth(STRANGER_ID),
    )

    assert response.status_code == 201
    assert response.json()['status'] == 'read'


@pytest.fixture
def sent(monkeypatch) -> list[tuple[int, str]]:
    """Перехватывает отправленные уведомления."""
    messages: list[tuple[int, str]] = []
    monkeypatch.setattr(
        notifications,
        'send_notification',
        lambda user_id, message: messages.append((user_id, message)),
    )
    return messages


@pytest.mark.asyncio
async def test_success_writes_log_and_notifies_once(
    client, sent, caplog
) -> None:
    caplog.set_level(logging.INFO, logger='backend.services')

    await patch_status(client, 'reading')
    assert 'want → reading' in caplog.text
    assert sent == []

    await patch_status(client, 'read')
    assert 'reading → read' in caplog.text
    assert sent == [(OWNER_ID, f'Книга {BOOK_ID} прочитана')]


@pytest.mark.asyncio
async def test_old_is_read_patch_notifies_too(client, sent) -> None:
    await client.patch(
        f'/api/v1/favorites/{FAVORITE_ID}', json={'is_read': True}
    )

    assert len(sent) == 1


@pytest.mark.asyncio
async def test_forbidden_transition_has_no_side_effects(
    client, sent, caplog
) -> None:
    await patch_status(client, 'read')
    sent.clear()
    caplog.clear()
    caplog.set_level(logging.INFO, logger='backend.services')

    response = await patch_status(client, 'want')

    assert response.status_code == 422
    assert sent == []
    assert 'Статус чтения изменён' not in caplog.text


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ('error', 'expected'),
    [
        (StaleDataError('версия устарела'), ConflictError),
        (RuntimeError('база упала на commit'), RuntimeError),
    ],
)
async def test_failed_commit_has_no_side_effects(
    session, monkeypatch, caplog, error, expected
) -> None:
    caplog.set_level(logging.INFO, logger='backend.services')
    tasks = BackgroundTasks()

    async def broken_commit() -> None:
        raise error

    monkeypatch.setattr(session, 'commit', broken_commit)

    with pytest.raises(expected):
        await change_reading_status(
            session, FAVORITE_ID, OWNER_ID, S.READ, tasks
        )

    assert tasks.tasks == []
    assert 'Статус чтения изменён' not in caplog.text


@pytest.mark.asyncio
async def test_notification_failure_keeps_new_status(
    client, session, monkeypatch, caplog
) -> None:
    def broken_send(user_id: int, message: str) -> None:
        raise RuntimeError('почта недоступна')

    monkeypatch.setattr(notifications, 'send_notification', broken_send)

    response = await patch_status(client, 'read')

    assert response.status_code == 200
    favorite = await session.get(Favorite, FAVORITE_ID)
    assert favorite.status == S.READ
    assert 'Не удалось отправить уведомление' in caplog.text
