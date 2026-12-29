import enum
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Enum, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.core.db import Base

if TYPE_CHECKING:
    from backend.models.book import Book
    from backend.models.user import User


class ReadingStatus(str, enum.Enum):
    """Статус чтения книги из избранного."""

    WANT = 'want'
    READING = 'reading'
    READ = 'read'
    ABANDONED = 'abandoned'


reading_status_enum = Enum(
    ReadingStatus,
    name='readingstatus',
    values_callable=lambda statuses: [status.value for status in statuses],
)


class Favorite(Base):
    user_id: Mapped[int] = mapped_column(
        ForeignKey('user.id', ondelete='CASCADE'), nullable=False
    )
    book_id: Mapped[int] = mapped_column(
        ForeignKey('book.id', ondelete='CASCADE'), nullable=False
    )
    status: Mapped[ReadingStatus] = mapped_column(
        reading_status_enum,
        default=ReadingStatus.WANT,
        server_default=ReadingStatus.WANT.value,
        nullable=False,
    )
    # Нужен фронту, меняется вместе со status.
    is_read: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    # Оптимистичная блокировка от одновременных изменений.
    version_id: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default='1'
    )

    __table_args__ = (
        UniqueConstraint(
            'user_id', 'book_id', name='unique_user_book_favorite'
        ),
    )
    __mapper_args__ = {'version_id_col': version_id}

    # Relationships
    user: Mapped['User'] = relationship(passive_deletes=True)
    book: Mapped['Book'] = relationship(passive_deletes=True)
