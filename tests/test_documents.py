from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.v1.endpoints.reports import router as reports_router
from backend.core.db import get_async_session
from backend.core.dependencies import get_current_user
from backend.core.exceptions import (
    ConflictError,
    NotFoundError,
    register_exception_handlers,
)
from backend.models.author import Author
from backend.models.book import Book
from backend.models.favorite import ReadingStatus
from backend.models.reading_history import ReadingHistory
from backend.models.user import User, UserRole
from backend.services import document as document_module
from backend.services.document import (
    NO_RATINGS_TEXT,
    DocumentService,
    format_avg_rating,
)

URL = '/api/v1/reports/documents/invoice/{}/pdf'
READ, READING, WANT = (
    ReadingStatus.READ,
    ReadingStatus.READING,
    ReadingStatus.WANT,
)


def make_user(user_id, username, first=None, last=None) -> User:
    return User(
        id=user_id,
        username=username,
        email=f'{username}@example.com',
        password='unused',
        first_name=first,
        last_name=last,
        role=UserRole.READER,
        is_active=True,
    )


READER = make_user(1, 'reader1', 'Анна', 'Иванова')
OTHER = make_user(2, 'reader2')
USERS = {u.id: u for u in (READER, OTHER)}

AUTHORS = {
    1: Author(id=1, full_name='Джордж Оруэлл'),
    2: Author(id=2, full_name='Михаил Булгаков'),
    3: Author(id=3, full_name='Габриэль Гарсиа Маркес'),
}
BOOKS = {
    10: Book(id=10, title='1984', pub_year=1949, author_id=1),
    20: Book(id=20, title='Мастер и Маргарита', pub_year=1967, author_id=2),
    30: Book(id=30, title='Сто лет одиночества', pub_year=1967, author_id=3),
}


def event(event_id, user, book_id, from_status, to_status, when):
    record = ReadingHistory(
        favorite_id=book_id,
        user_id=user.id,
        book_id=book_id,
        from_status=from_status,
        to_status=to_status,
        changed_at=when,
    )
    record.id = event_id
    return record


def day(month, dd):
    return datetime(2026, month, dd, tzinfo=timezone.utc)


# История reader1: «1984» прочитана дважды (повторное прочтение),
# сейчас книга снова в статусе «reading».
HISTORY = [
    event(1, READER, 10, WANT, READ, day(3, 15)),
    event(2, READER, 10, READ, READING, day(5, 1)),
    event(3, READER, 10, READING, READ, day(6, 20)),
    event(4, READER, 20, WANT, READ, day(7, 1)),
    event(5, READER, 30, WANT, READ, day(8, 28)),
    event(6, READER, 30, READ, READING, day(9, 1)),
    event(7, OTHER, 20, WANT, READ, day(4, 4)),
    event(8, READER, 20, WANT, READING, day(2, 2)),
]
RATINGS = {10: (4.6667, 3), 20: (5.0, 1)}


class FakeResult:
    def __init__(self, row):
        self.row = row

    def first(self):
        return self.row

    def one(self):
        return self.row


class FakeDocumentSession:
    """Первый execute — событие с join, второй — агрегат оценок."""

    def __init__(self):
        self.history = {r.id: r for r in HISTORY}
        self.book_id = None

    async def execute(self, statement):
        if self.book_id is None:
            params = statement.compile().params
            record = self.history.get(next(iter(params.values())))
            if record is None:
                return FakeResult(None)
            book = BOOKS[record.book_id]
            self.book_id = book.id
            row = (record, USERS[record.user_id], book, AUTHORS[book.author_id])
            return FakeResult(row)
        rating = RATINGS.get(self.book_id, (None, 0))
        self.book_id = None
        return FakeResult(rating)


def service(user=READER) -> DocumentService:
    return DocumentService(FakeDocumentSession(), user)


# --- Форматирование и контекст -------------------------------------------


def test_format_avg_rating_rounds_and_counts():
    assert format_avg_rating(4.6667, 3) == '4.7 из 5 (отзывов: 3)'


def test_format_avg_rating_without_reviews():
    assert format_avg_rating(None, 0) == NO_RATINGS_TEXT


async def test_context_uses_history_event():
    context = await service().build_invoice_context(1)

    assert context['record_id'] == 1
    assert context['reader_name'] == 'Анна Иванова'
    assert context['book_title'] == '1984'
    assert context['author_name'] == 'Джордж Оруэлл'
    assert context['read_at'] == '15.03.2026'
    assert context['avg_rating'] == '4.7 из 5 (отзывов: 3)'


async def test_context_without_reviews():
    context = await service().build_invoice_context(5)

    assert context['avg_rating'] == NO_RATINGS_TEXT


async def test_reader_without_name_uses_username():
    context = await service(OTHER).build_invoice_context(7)

    assert context['reader_name'] == 'reader2'


async def test_repeat_reading_gives_separate_documents():
    first = await service().build_invoice_context(1)
    second = await service().build_invoice_context(3)

    assert first['book_title'] == second['book_title'] == '1984'
    assert (first['record_id'], first['read_at']) == (1, '15.03.2026')
    assert (second['record_id'], second['read_at']) == (3, '20.06.2026')


async def test_document_available_after_status_changed_back():
    # Событие 5 — прочтение, событие 6 — возврат в «reading».
    context = await service().build_invoice_context(5)

    assert context['book_title'] == 'Сто лет одиночества'


@pytest.mark.parametrize('order_id', [2, 6, 8])
async def test_non_read_event_raises_conflict(order_id):
    with pytest.raises(ConflictError):
        await service().build_invoice_context(order_id)


@pytest.mark.parametrize('order_id', [7, 999])
async def test_foreign_or_missing_event_raises_not_found(order_id):
    with pytest.raises(NotFoundError):
        await service().build_invoice_context(order_id)


async def test_html_contains_all_fields():
    svc = service()
    html = svc.render_invoice_html(await svc.build_invoice_context(4))

    for text in (
        'Запись читательского дневника', 'Мастер и Маргарита',
        'Михаил Булгаков', 'Анна Иванова', '01.07.2026',
        '5.0 из 5 (отзывов: 1)',
    ):
        assert text in html


def test_html_escapes_values():
    html = DocumentService.render_invoice_html(
        {'book_title': '<script>x</script>'}
    )
    assert '<script>x</script>' not in html


# --- Эндпоинт ------------------------------------------------------------


@pytest.fixture
def make_client(monkeypatch):
    def factory(user=READER, real_pdf=False):
        if not real_pdf:
            monkeypatch.setattr(
                document_module,
                'render_pdf',
                lambda html: b'%PDF-fake\n' + html.encode(),
            )
        app = FastAPI()
        register_exception_handlers(app)
        app.include_router(reports_router, prefix='/api/v1/reports')
        if user is not None:
            app.dependency_overrides[get_current_user] = lambda: user

        async def override_session():
            yield FakeDocumentSession()

        app.dependency_overrides[get_async_session] = override_session
        return TestClient(app)

    return factory


@pytest.mark.parametrize(
    ('order_id', 'title'),
    [(1, '1984'), (4, 'Мастер и Маргарита'), (5, 'Сто лет одиночества')],
)
def test_endpoint_returns_pdf_for_finished_books(make_client, order_id, title):
    response = make_client().get(URL.format(order_id))

    assert response.status_code == 200
    assert response.headers['content-type'] == 'application/pdf'
    assert (
        f'filename="invoice_{order_id}.pdf"'
        in response.headers['content-disposition']
    )
    assert response.content.startswith(b'%PDF')
    assert title in response.content.decode()


def test_endpoint_non_read_event_returns_409(make_client):
    response = make_client().get(URL.format(2))

    assert response.status_code == 409
    assert response.json() == {
        'detail': 'Документ доступен только для дочитанных книг'
    }


@pytest.mark.parametrize('order_id', [7, 999])
def test_endpoint_foreign_or_missing_returns_404(make_client, order_id):
    assert make_client().get(URL.format(order_id)).status_code == 404


def test_endpoint_requires_auth(make_client):
    assert make_client(user=None).get(URL.format(1)).status_code == 401


def test_endpoint_real_pdf_differs_per_book(make_client):
    pytest.importorskip('weasyprint', exc_type=OSError)
    client = make_client(real_pdf=True)

    pdfs = [client.get(URL.format(i)).content for i in (1, 4, 5)]

    assert all(pdf.startswith(b'%PDF') for pdf in pdfs)
    assert len(set(pdfs)) == 3
