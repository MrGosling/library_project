from datetime import date, datetime, time, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.exceptions import ValidationError
from backend.models.book import book_category
from backend.models.category import Category
from backend.models.favorite import ReadingStatus
from backend.models.reading_history import ReadingHistory
from backend.schemas.reports import CategorySales


class AnalyticsService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def sales_by_category(
        self, date_from: date, date_to: date
    ) -> list[CategorySales]:
        """Число завершённых прочтений по категориям за выбранные даты."""
        if date_from > date_to:
            raise ValidationError('Дата начала должна быть не позже даты окончания')

        start = datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        end = datetime.combine(date_to, time.max, tzinfo=timezone.utc)

        completed_books = func.count(ReadingHistory.id).label('completed_books')
        result = await self.session.execute(
            select(Category.name, completed_books)
            .select_from(ReadingHistory)
            .join(book_category, book_category.c.book_id == ReadingHistory.book_id)
            .join(Category, Category.id == book_category.c.category_id)
            .where(
                ReadingHistory.to_status == ReadingStatus.READ,
                ReadingHistory.changed_at >= start,
                ReadingHistory.changed_at <= end,
            )
            .group_by(Category.id, Category.name)
            .order_by(completed_books.desc(), Category.name, Category.id)
        )
        return [
            CategorySales(category=name, completed_books=count)
            for name, count in result.all()
        ]
