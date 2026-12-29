from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.core.db import Base
from backend.models.favorite import ReadingStatus, reading_status_enum


class ReadingHistory(Base):
    """Запись о смене статуса чтения: кто, какая книга, откуда, куда, когда."""

    __tablename__ = 'reading_history'

    favorite_id: Mapped[int] = mapped_column(
        ForeignKey('favorite.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey('user.id', ondelete='CASCADE'), nullable=False
    )
    book_id: Mapped[int] = mapped_column(
        ForeignKey('book.id', ondelete='CASCADE'), nullable=False
    )
    from_status: Mapped[ReadingStatus] = mapped_column(
        reading_status_enum, nullable=False
    )
    to_status: Mapped[ReadingStatus] = mapped_column(
        reading_status_enum, nullable=False
    )
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
