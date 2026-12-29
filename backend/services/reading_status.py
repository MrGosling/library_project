import asyncio
import logging

from fastapi import BackgroundTasks
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.exc import StaleDataError

from backend.core.exceptions import (
    ConflictError,
    InvalidStatusTransitionError,
    NotFoundError,
)
from backend.models.book import Book
from backend.models.favorite import Favorite, ReadingStatus
from backend.models.reading_history import ReadingHistory
from backend.services.notifications import notify_book_read

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
RETRY_DELAY_SECONDS = 0.05

ALLOWED_TRANSITIONS: dict[ReadingStatus, frozenset[ReadingStatus]] = {
    ReadingStatus.WANT: frozenset(
        {ReadingStatus.READING, ReadingStatus.READ, ReadingStatus.ABANDONED}
    ),
    ReadingStatus.READING: frozenset(
        {ReadingStatus.READ, ReadingStatus.ABANDONED}
    ),
    ReadingStatus.READ: frozenset({ReadingStatus.READING}),
    ReadingStatus.ABANDONED: frozenset(
        {ReadingStatus.READING, ReadingStatus.WANT}
    ),
}


def validate_transition(
    current: ReadingStatus, new: ReadingStatus
) -> None:
    """Проверить, что переход current → new разрешён."""
    if current == new:
        raise InvalidStatusTransitionError(
            f'Книга уже в статусе «{new.value}»'
        )
    if new not in ALLOWED_TRANSITIONS[current]:
        raise InvalidStatusTransitionError(
            f'Нельзя сменить статус «{current.value}» на «{new.value}»'
        )


async def get_user_favorite(
    session: AsyncSession, favorite_id: int, user_id: int
) -> Favorite:
    """Найти запись избранного этого пользователя или бросить 404."""
    favorite = await session.get(Favorite, favorite_id)
    # 404, а не 403: посторонний не узнает, что такая запись есть.
    if favorite is None or favorite.user_id != user_id:
        raise NotFoundError('Favorite not found')
    return favorite


async def increment_read_count(session: AsyncSession, book_id: int) -> None:
    """Счётчик растёт в SQL, чтобы не терять одновременные прочтения."""
    await session.execute(
        update(Book)
        .where(Book.id == book_id)
        .values(read_count=Book.read_count + 1)
    )


async def record_initial_read(
    session: AsyncSession, favorite: Favorite
) -> None:
    """Книга добавлена в избранное сразу прочитанной: событие want → read.

    Вызывать после flush (нужен favorite.id), до commit — всё в одной
    транзакции с созданием записи.
    """
    session.add(
        ReadingHistory(
            favorite_id=favorite.id,
            user_id=favorite.user_id,
            book_id=favorite.book_id,
            from_status=ReadingStatus.WANT,
            to_status=ReadingStatus.READ,
        )
    )
    await increment_read_count(session, favorite.book_id)


async def _save_status_change(
    session: AsyncSession, favorite: Favorite, new_status: ReadingStatus
) -> None:
    """Сохранить статус, историю и счётчик книги одной транзакцией."""
    old_status = favorite.status
    try:
        favorite.status = new_status
        favorite.is_read = new_status == ReadingStatus.READ

        session.add(
            ReadingHistory(
                favorite_id=favorite.id,
                user_id=favorite.user_id,
                book_id=favorite.book_id,
                from_status=old_status,
                to_status=new_status,
            )
        )
        if new_status == ReadingStatus.READ:
            await increment_read_count(session, favorite.book_id)

        await session.commit()
    except Exception:
        await session.rollback()
        raise


async def change_reading_status(
    session: AsyncSession,
    favorite_id: int,
    user_id: int,
    new_status: ReadingStatus,
    background_tasks: BackgroundTasks | None = None,
) -> Favorite:
    """Сменить статус чтения книги в избранном пользователя.

    При конфликте версий запись читается заново и правила проверяются
    ещё раз: после чужого изменения переход мог стать недопустимым.
    """
    for attempt in range(1, MAX_ATTEMPTS + 1):
        favorite = await get_user_favorite(session, favorite_id, user_id)
        old_status = favorite.status
        book_id = favorite.book_id
        validate_transition(old_status, new_status)

        try:
            await _save_status_change(session, favorite, new_status)
            break
        except StaleDataError as exc:
            logger.warning(
                'Конфликт версий: избранное %s, попытка %s из %s',
                favorite_id,
                attempt,
                MAX_ATTEMPTS,
            )
            if attempt == MAX_ATTEMPTS:
                raise ConflictError(
                    'Статус уже изменён другим запросом, обновите данные'
                ) from exc
            await asyncio.sleep(RETRY_DELAY_SECONDS * attempt)

    logger.info(
        'Статус чтения изменён: пользователь %s, книга %s, %s → %s',
        user_id,
        book_id,
        old_status.value,
        new_status.value,
    )
    if background_tasks is not None and new_status == ReadingStatus.READ:
        background_tasks.add_task(notify_book_read, user_id, book_id)

    await session.refresh(favorite)
    return favorite
