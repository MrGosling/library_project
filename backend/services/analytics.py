from datetime import date, datetime, time, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.exceptions import ValidationError
from backend.models.book import book_category
from backend.models.category import Category
from backend.models.favorite import ReadingStatus
from backend.models.reading_history import ReadingHistory
from backend.models.review import Review
from backend.schemas.reports import CategoryReadings


class AnalyticsService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def readings_by_category(
        self, date_from: date, date_to: date
    ) -> list[CategoryReadings]:
        """Прочтения за период и средние оценки дочитанных книг по категориям."""
        if date_from > date_to:
            raise ValidationError('Дата начала должна быть не позже даты окончания')

        start = datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        end = datetime.combine(date_to, time.max, tzinfo=timezone.utc)

        # Сначала считаем прочтения каждой книги. Отзывы не должны
        # увеличивать число прочтений, а повторные прочтения — вес отзыва.
        completed_by_book = (
            select(
                ReadingHistory.book_id,
                func.count(ReadingHistory.id).label('read_count'),
            )
            .where(
                ReadingHistory.to_status == ReadingStatus.READ,
                ReadingHistory.changed_at >= start,
                ReadingHistory.changed_at <= end,
            )
            .group_by(ReadingHistory.book_id)
            .cte('completed_by_book')
        )
        counts = (
            select(
                book_category.c.category_id,
                func.sum(completed_by_book.c.read_count).label('completed_books'),
            )
            .select_from(book_category)
            .join(
                completed_by_book,
                completed_by_book.c.book_id == book_category.c.book_id,
            )
            .group_by(book_category.c.category_id)
            .subquery()
        )
        ratings = (
            select(
                book_category.c.category_id,
                func.avg(Review.rating).label('avg_rating'),
            )
            .select_from(book_category)
            .join(
                completed_by_book,
                completed_by_book.c.book_id == book_category.c.book_id,
            )
            .join(Review, Review.book_id == book_category.c.book_id)
            .group_by(book_category.c.category_id)
            .subquery()
        )
        result = await self.session.execute(
            select(Category.name, counts.c.completed_books, ratings.c.avg_rating)
            .select_from(Category)
            .join(counts, counts.c.category_id == Category.id)
            .outerjoin(ratings, ratings.c.category_id == Category.id)
            .order_by(counts.c.completed_books.desc(), Category.name, Category.id)
        )
        return [
            CategoryReadings(
                category=name,
                completed_books=int(count),
                avg_rating=round(float(avg), 2) if avg is not None else None,
            )
            for name, count, avg in result.all()
        ]
