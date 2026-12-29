"""Тесты гонок при смене статуса чтения.

База — SQLite в файле: у каждого запроса своё соединение, как в жизни.
"""

import asyncio
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm.exc import StaleDataError
from sqlalchemy.pool import NullPool

import backend.models  # noqa: F401 — регистрируем все модели в Base.metadata
from backend.core.db import Base
from backend.core.exceptions import (
    ConflictError,
    InvalidStatusTransitionError,
)
from backend.models.author import Author
from backend.models.book import Book
from backend.models.favorite import Favorite, ReadingStatus
from backend.models.reading_history import ReadingHistory
from backend.models.user import User
from backend.services import reading_status
from backend.services.reading_status import (
    MAX_ATTEMPTS,
    change_reading_status,
)

S = ReadingStatus
USERS = 5


@pytest_asyncio.fixture
async def session_factory(
    tmp_path, monkeypatch
) -> AsyncIterator[async_sessionmaker]:
    monkeypatch.setattr(reading_status, 'RETRY_DELAY_SECONDS', 0)
    engine = create_async_engine(
        f'sqlite+aiosqlite:///{tmp_path / "race.db"}', poolclass=NullPool
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        session.add(Author(id=1, full_name='Тестовый автор'))
        await session.flush()
        session.add(Book(id=1, title='Книга', pub_year=2000, author_id=1))
        session.add_all(
            User(
                id=i, username=f'u{i}', email=f'u{i}@example.com', password='x'
            )
            for i in range(1, USERS + 1)
        )
        await session.flush()
        # У каждого пользователя id избранного совпадает с его id.
        session.add_all(
            Favorite(id=i, user_id=i, book_id=1) for i in range(1, USERS + 1)
        )
        await session.commit()

    yield factory
    await engine.dispose()


def read_together(monkeypatch, requests: int) -> None:
    """Запросы продолжат работу, только когда запись прочитают все."""
    original = reading_status.get_user_favorite
    everyone_read = asyncio.Event()
    reads = 0

    async def synchronized(session, favorite_id, user_id):
        nonlocal reads
        favorite = await original(session, favorite_id, user_id)
        reads += 1
        if reads >= requests:
            everyone_read.set()
        await asyncio.wait_for(everyone_read.wait(), timeout=5)
        return favorite

    monkeypatch.setattr(reading_status, 'get_user_favorite', synchronized)


async def run_parallel(session_factory, calls: list[tuple[int, S]]) -> list:
    """Выполнить смены статуса параллельно, каждую в своей сессии."""

    async def one(user_id: int, status: S):
        async with session_factory() as session:
            return await change_reading_status(
                session, user_id, user_id, status
            )

    return await asyncio.gather(
        *(one(user_id, status) for user_id, status in calls),
        return_exceptions=True,
    )


async def load_state(session_factory) -> tuple[Favorite, int, list]:
    async with session_factory() as session:
        favorite = await session.get(Favorite, 1)
        read_count = await session.scalar(select(Book.read_count))
        history = await session.scalars(
            select(ReadingHistory).order_by(ReadingHistory.id)
        )
        steps = [(h.from_status, h.to_status) for h in history]
        return favorite, read_count, steps


@pytest.mark.asyncio
async def test_parallel_same_status_is_applied_once(
    session_factory, monkeypatch
) -> None:
    read_together(monkeypatch, requests=5)

    results = await run_parallel(session_factory, [(1, S.READ)] * 5)

    # Один запрос успел, остальные после повтора видят, что книга прочитана.
    assert sum(isinstance(r, Favorite) for r in results) == 1
    assert (
        sum(isinstance(r, InvalidStatusTransitionError) for r in results) == 4
    )
    favorite, read_count, steps = await load_state(session_factory)
    assert favorite.status == S.READ
    assert favorite.version_id == 2
    assert read_count == 1
    assert steps == [(S.WANT, S.READ)]


@pytest.mark.asyncio
async def test_parallel_readers_do_not_lose_read_count(
    session_factory, monkeypatch
) -> None:
    read_together(monkeypatch, requests=USERS)

    results = await run_parallel(
        session_factory, [(i, S.READ) for i in range(1, USERS + 1)]
    )

    assert all(isinstance(r, Favorite) for r in results)
    _, read_count, steps = await load_state(session_factory)
    assert read_count == USERS
    assert len(steps) == USERS


@pytest.mark.asyncio
async def test_retry_applies_change_to_fresh_record(session_factory) -> None:
    async with session_factory() as first, session_factory() as second:
        await second.get(Favorite, 1)  # второй запрос помнит версию 1
        await change_reading_status(first, 1, 1, S.READING)

        favorite = await change_reading_status(second, 1, 1, S.READ)

    assert favorite.status == S.READ
    assert favorite.version_id == 3
    _, read_count, steps = await load_state(session_factory)
    assert read_count == 1
    # Второй переход посчитан от свежего статуса, а не от устаревшего want.
    assert steps == [(S.WANT, S.READING), (S.READING, S.READ)]


@pytest.mark.asyncio
async def test_retry_gives_up_after_max_attempts(
    session_factory, monkeypatch
) -> None:
    attempts = 0

    async with session_factory() as session:

        async def always_stale() -> None:
            nonlocal attempts
            attempts += 1
            raise StaleDataError('версия устарела')

        monkeypatch.setattr(session, 'commit', always_stale)
        with pytest.raises(ConflictError):
            await change_reading_status(session, 1, 1, S.READ)

    assert attempts == MAX_ATTEMPTS
    favorite, read_count, steps = await load_state(session_factory)
    assert favorite.status == S.WANT
    assert read_count == 0
    assert steps == []
