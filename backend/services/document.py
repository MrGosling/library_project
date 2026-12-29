import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.exceptions import ConflictError, NotFoundError
from backend.models.author import Author
from backend.models.book import Book
from backend.models.favorite import ReadingStatus
from backend.models.reading_history import ReadingHistory
from backend.models.review import Review
from backend.models.user import User

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / 'templates'
INVOICE_TEMPLATE = 'invoice.html'

NO_RATINGS_TEXT = 'оценок пока нет'

_templates = Environment(
    loader=FileSystemLoader(TEMPLATES_DIR),
    autoescape=select_autoescape(['html']),
)


@dataclass
class FinishedReading:
    """Событие «прочитано» из истории вместе с читателем, книгой и автором."""

    record: ReadingHistory
    reader: User
    book: Book
    author: Author


def format_reader_name(user: User) -> str:
    full_name = ' '.join(
        part for part in (user.first_name, user.last_name) if part
    )
    return full_name or user.username


def format_date(value: datetime) -> str:
    return value.strftime('%d.%m.%Y')


def format_avg_rating(avg: float | None, count: int) -> str:
    if not count or avg is None:
        return NO_RATINGS_TEXT
    return f'{float(avg):.1f} из 5 (отзывов: {count})'


def render_pdf(html: str) -> bytes:
    """Рендер HTML в PDF. Импорт ленивый: WeasyPrint требует Pango."""
    from weasyprint import HTML

    return HTML(string=html, base_url=str(TEMPLATES_DIR)).write_pdf()


class DocumentService:
    """Формирование записей читательского дневника (PDF)."""

    def __init__(self, session: AsyncSession, user: User) -> None:
        self.session = session
        self.user = user

    async def get_finished_record(self, order_id: int) -> FinishedReading:
        """Событие истории текущего пользователя о прочтении книги.

        Текущий статус книги в избранном не проверяется: если книгу
        дочитали, а потом вернули в «читаю», документ о прошлом прочтении
        остаётся доступным.
        """
        result = await self.session.execute(
            select(ReadingHistory, User, Book, Author)
            .join(User, User.id == ReadingHistory.user_id)
            .join(Book, Book.id == ReadingHistory.book_id)
            .join(Author, Author.id == Book.author_id)
            .where(ReadingHistory.id == order_id)
        )
        row = result.first()
        if row is None or row[0].user_id != self.user.id:
            raise NotFoundError('Reading record not found')
        record, reader, book, author = row
        if record.to_status != ReadingStatus.READ:
            raise ConflictError(
                'Документ доступен только для дочитанных книг'
            )
        return FinishedReading(record, reader, book, author)

    async def get_book_rating(self, book_id: int) -> tuple[float | None, int]:
        result = await self.session.execute(
            select(func.avg(Review.rating), func.count(Review.id)).where(
                Review.book_id == book_id
            )
        )
        avg, count = result.one()
        return avg, count or 0

    async def build_invoice_context(self, order_id: int) -> dict[str, Any]:
        reading = await self.get_finished_record(order_id)
        avg, count = await self.get_book_rating(reading.book.id)
        return {
            'record_id': reading.record.id,
            'reader_name': format_reader_name(reading.reader),
            'book_title': reading.book.title,
            'author_name': reading.author.full_name,
            'read_at': format_date(reading.record.changed_at),
            'avg_rating': format_avg_rating(avg, count),
            'generated_at': datetime.now(timezone.utc).strftime(
                '%d.%m.%Y %H:%M UTC'
            ),
        }

    @staticmethod
    def render_invoice_html(context: dict[str, Any]) -> str:
        return _templates.get_template(INVOICE_TEMPLATE).render(**context)

    async def generate_invoice_pdf(self, order_id: int) -> bytes:
        context = await self.build_invoice_context(order_id)
        html = self.render_invoice_html(context)
        # WeasyPrint синхронный и ресурсоёмкий: не блокируем event loop.
        return await asyncio.to_thread(render_pdf, html)
