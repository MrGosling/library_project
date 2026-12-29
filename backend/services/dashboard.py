from datetime import datetime, time, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.book import Book
from backend.models.favorite import ReadingStatus
from backend.models.reading_history import ReadingHistory
from backend.models.review import Review
from backend.models.user import User, UserRole
from backend.schemas.reports import (
    KPISummary,
    ReportPeriod,
    SalesChartData,
    TopProduct,
)


PERIOD_DAYS = {'week': 7, 'month': 30, 'year': 365}


def period_bounds(period: ReportPeriod) -> tuple[datetime, datetime]:
    """Последние 7/30/365 календарных дней, включая сегодня (UTC)."""
    end = datetime.combine(
        datetime.now(timezone.utc).date() + timedelta(days=1),
        time.min,
        tzinfo=timezone.utc,
    )
    return end - timedelta(days=PERIOD_DAYS[period]), end


class DashboardService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_kpi_summary(self, period: ReportPeriod) -> KPISummary:
        start, end = period_bounds(period)

        new_readers = await self.session.scalar(
            select(func.count(User.id)).where(
                User.role == UserRole.READER,
                User.created_at >= start,
                User.created_at < end,
            )
        )
        completed_books = await self.session.scalar(
            select(func.count(ReadingHistory.id)).where(
                ReadingHistory.to_status == ReadingStatus.READ,
                ReadingHistory.changed_at >= start,
                ReadingHistory.changed_at < end,
            )
        )
        # Средняя оценка за всё время, независимо от выбранного периода.
        avg_rating = await self.session.scalar(select(func.avg(Review.rating)))

        return KPISummary(
            period=period,
            new_readers=new_readers,
            completed_books=completed_books,
            avg_rating=round(float(avg_rating), 2) if avg_rating is not None else None,
        )

    async def get_sales_chart_data(
        self, period: ReportPeriod
    ) -> list[SalesChartData]:
        start, end = period_bounds(period)

        # В PostgreSQL приводим дату события к UTC, как и границы периода.
        timestamp = ReadingHistory.changed_at
        if self.session.get_bind().dialect.name == 'postgresql':
            timestamp = func.timezone('UTC', timestamp)
        day = func.date(timestamp)
        result = await self.session.execute(
            select(day, func.count(ReadingHistory.id))
            .where(
                ReadingHistory.to_status == ReadingStatus.READ,
                ReadingHistory.changed_at >= start,
                ReadingHistory.changed_at < end,
            )
            .group_by(day)
            .order_by(day)
        )
        counts = {str(day): count for day, count in result.all()}

        return [
            SalesChartData(
                date=start.date() + timedelta(days=offset),
                total=counts.get(
                    (start.date() + timedelta(days=offset)).isoformat(), 0
                ),
            )
            for offset in range(PERIOD_DAYS[period])
        ]

    async def get_top_products(self, limit: int) -> list[TopProduct]:
        read_count = func.count(ReadingHistory.id).label('read_count')
        result = await self.session.execute(
            select(Book.id, Book.title, read_count)
            .join(ReadingHistory, ReadingHistory.book_id == Book.id)
            .where(ReadingHistory.to_status == ReadingStatus.READ)
            .group_by(Book.id, Book.title)
            .order_by(read_count.desc(), Book.id)
            .limit(limit)
        )
        return [
            TopProduct(book_id=book_id, title=title, read_count=count)
            for book_id, title, count in result.all()
        ]
