import csv
from datetime import datetime, time, timedelta, timezone
from io import BytesIO, StringIO
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import httpx
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from backend.core.config import settings
from backend.core.db import Base, get_async_session
from backend.core.security import create_access_token
from backend.main import app
from backend.models.author import Author
from backend.models.book import Book
from backend.models.category import Category
from backend.models.favorite import Favorite, ReadingStatus
from backend.models.reading_history import ReadingHistory
from backend.models.review import Review
from backend.models.user import User, UserRole

URL = '/api/v1/reports'
TODAY = datetime.now(timezone.utc).date()
MIDNIGHT = datetime.combine(TODAY, time.min, tzinfo=timezone.utc)


def ago(days):
    return MIDNIGHT - timedelta(days=days)


async def seed(session):
    author = Author(full_name='Автор')
    fiction = Category(name='Художественная литература')
    history = Category(name='История')
    no_reviews = Category(name='Без отзывов')
    session.add_all([author, fiction, history, no_reviews])
    await session.flush()

    books = [
        Book(title='Книга А', pub_year=2000, author_id=author.id,
             categories=[fiction]),
        Book(title='Книга Б', pub_year=2001, author_id=author.id,
             categories=[fiction, history]),
        Book(title='Книга В', pub_year=2002, author_id=author.id,
             categories=[no_reviews]),
        Book(title='Книга Г', pub_year=2003, author_id=author.id,
             categories=[fiction]),
    ]
    readers = [
        User(username=f'reader{i}', email=f'reader{i}@example.com',
             password='unused', created_at=ago(days), role=UserRole.READER)
        for i, days in enumerate([0, 6, 7, 29, 30, 364, 365], start=1)
    ]
    session.add_all([*books, *readers])
    await session.flush()

    # Включая повторное прочтение и возврат в «читаю».
    favorite_a = Favorite(user_id=readers[0].id, book_id=books[0].id,
                          status=ReadingStatus.READING)
    favorite_b = Favorite(user_id=readers[1].id, book_id=books[1].id,
                          status=ReadingStatus.READ, is_read=True)
    favorite_c = Favorite(user_id=readers[2].id, book_id=books[2].id)
    session.add_all([favorite_a, favorite_b, favorite_c])
    await session.flush()

    def event(favorite, days, old, new, offset=timedelta()):
        return ReadingHistory(
            favorite_id=favorite.id, user_id=favorite.user_id,
            book_id=favorite.book_id, from_status=old, to_status=new,
            changed_at=ago(days) + offset,
        )

    want, reading, read = (
        ReadingStatus.WANT, ReadingStatus.READING, ReadingStatus.READ
    )
    session.add_all([
        event(favorite_a, 29, want, read),
        event(favorite_a, 8, read, reading),
        event(favorite_a, 6, reading, read),
        event(favorite_a, 0, read, reading),
        event(favorite_b, 30, want, read),
        event(favorite_b, 7, read, reading),
        event(favorite_b, 0, reading, read, timedelta(hours=23, minutes=59)),
        event(favorite_c, 364, want, reading),
        # Прочтение до начала годового периода.
        event(favorite_c, 365, reading, read),
        event(favorite_c, 1, read, reading),
        Review(rating=5, book_id=books[0].id, user_id=readers[0].id),
        Review(rating=4, book_id=books[0].id, user_id=readers[1].id),
        # Отзыв к книге, которую в выбранный период не дочитывали.
        Review(rating=1, book_id=books[3].id, user_id=readers[0].id),
        Review(rating=2, book_id=books[1].id, user_id=readers[1].id),
    ])
    await session.commit()


@pytest_asyncio.fixture
async def reports_client(request, monkeypatch):
    engine = create_async_engine(
        'sqlite+aiosqlite://',
        poolclass=StaticPool,
    )
    monkeypatch.setattr(settings, 'secret_key', 'test-only-reports-secret')
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)

    async with sessions() as session:
        session.add(User(
            username='admin', email='admin@example.com', password='unused',
            role=UserRole.ADMIN, created_at=MIDNIGHT,
        ))
        if getattr(request, 'param', True):
            await seed(session)
        else:
            await session.commit()

    async def override_session():
        async with sessions() as session:
            yield session

    app.dependency_overrides[get_async_session] = override_session
    token = create_access_token({'sub': 'admin@example.com'})
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url='http://test',
            headers={'Authorization': f'Bearer {token}'},
        ) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_async_session, None)
        await engine.dispose()


@pytest.mark.parametrize(
    ('period', 'readers', 'completed'),
    [('week', 2, 2), ('month', 4, 3), ('year', 6, 4)],
)
async def test_kpi(reports_client, period, readers, completed):
    response = await reports_client.get(f'{URL}/dashboard/kpi?period={period}')
    assert response.status_code == 200
    assert response.json() == {
        'period': period,
        'new_readers': readers,
        'completed_books': completed,
        'avg_rating': 3.0,
    }


@pytest.mark.parametrize(
    ('period', 'days', 'completed'),
    [('week', 7, 2), ('month', 30, 3), ('year', 365, 4)],
)
async def test_chart(reports_client, period, days, completed):
    response = await reports_client.get(
        f'{URL}/dashboard/reading-chart?period={period}'
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data) == days
    assert data[0]['date'] == ago(days - 1).date().isoformat()
    assert data[-1] == {'date': TODAY.isoformat(), 'total': 1}
    assert sum(row['total'] for row in data) == completed
    assert data[-2]['total'] == 0
    assert data[-7]['total'] == 1


async def test_top_books(reports_client):
    response = await reports_client.get(f'{URL}/dashboard/top-books?limit=2')
    assert response.status_code == 200
    data = response.json()
    assert [(row['title'], row['read_count']) for row in data] == [
        ('Книга А', 2), ('Книга Б', 2)
    ]
    assert data[0]['book_id'] < data[1]['book_id']


@pytest.mark.parametrize('reports_client', [False], indirect=True)
async def test_empty_dashboard(reports_client):
    kpi = (await reports_client.get(f'{URL}/dashboard/kpi')).json()
    assert kpi == {
        'period': 'month', 'new_readers': 0,
        'completed_books': 0, 'avg_rating': None,
    }
    chart = (await reports_client.get(f'{URL}/dashboard/reading-chart')).json()
    assert len(chart) == 7 and all(row['total'] == 0 for row in chart)
    assert (await reports_client.get(f'{URL}/dashboard/top-books')).json() == []


@pytest.mark.parametrize('path', [
    '/dashboard/kpi?period=bad',
    '/dashboard/reading-chart?period=bad',
    '/dashboard/top-books?limit=0',
])
async def test_invalid_dashboard_parameters(reports_client, path):
    assert (await reports_client.get(URL + path)).status_code == 422


@pytest.mark.parametrize('path', [
    '/dashboard/kpi', '/dashboard/reading-chart', '/dashboard/top-books',
    '/analytics/readings-by-category?date_from=2026-01-01&date_to=2026-01-31',
    '/analytics/readings-by-category/csv?date_from=2026-01-01&date_to=2026-01-31',
    '/analytics/readings-by-category/excel?date_from=2026-01-01&date_to=2026-01-31',
])
async def test_reports_permissions(reports_client, path):
    assert (await reports_client.get(
        URL + path, headers={'Authorization': ''}
    )).status_code == 401
    token = create_access_token({'sub': 'reader1@example.com'})
    assert (await reports_client.get(
        URL + path, headers={'Authorization': f'Bearer {token}'}
    )).status_code == 403


ANALYTICS = '/analytics/readings-by-category'
WEEK_DATA = [
    {'category': 'Художественная литература', 'completed_books': 2, 'avg_rating': 3.67},
    {'category': 'История', 'completed_books': 1, 'avg_rating': 2.0},
]


def dates(date_from, date_to):
    return {'date_from': date_from.isoformat(), 'date_to': date_to.isoformat()}


async def test_category_report(reports_client):
    response = await reports_client.get(
        URL + ANALYTICS, params=dates(ago(6).date(), TODAY)
    )
    assert response.status_code == 200
    assert response.json() == WEEK_DATA


async def test_category_report_includes_last_day(reports_client):
    response = await reports_client.get(
        URL + ANALYTICS, params=dates(TODAY, TODAY)
    )
    assert response.status_code == 200
    # Книга Б дочитана в 23:59 и входит в обе категории.
    assert response.json() == [
        {'category': 'История', 'completed_books': 1, 'avg_rating': 2.0},
        {'category': 'Художественная литература', 'completed_books': 1, 'avg_rating': 2.0},
    ]


async def test_category_rating_not_weighted_by_rereads(reports_client):
    response = await reports_client.get(
        URL + ANALYTICS, params=dates(ago(29).date(), TODAY)
    )
    assert response.status_code == 200
    # Книга А дочитана дважды, но её отзывы учитываются по одному разу.
    # Отзыв к недочитанной книге Г не входит в среднюю оценку.
    assert response.json() == [
        {'category': 'Художественная литература', 'completed_books': 3, 'avg_rating': 3.67},
        {'category': 'История', 'completed_books': 1, 'avg_rating': 2.0},
    ]


def read_xlsx(content):
    """Проверяем значения в настоящем XLSX без новой тестовой зависимости."""
    ns = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    with ZipFile(BytesIO(content)) as workbook:
        strings = ET.fromstring(workbook.read('xl/sharedStrings.xml'))
        strings = [
            ''.join(item.itertext()) for item in strings.findall('s:si', ns)
        ]
        sheet = ET.fromstring(workbook.read('xl/worksheets/sheet1.xml'))
        rows = []
        for row in sheet.findall('s:sheetData/s:row', ns):
            values = []
            for cell in row.findall('s:c', ns):
                value = cell.findtext('s:v', namespaces=ns)
                values.append(
                    strings[int(value)] if cell.get('t') == 's'
                    else float(value) if value is not None else None
                )
            rows.append(values)
    return rows


@pytest.mark.parametrize(
    ('reports_client', 'from_days', 'to_days', 'expected'),
    [
        (True, 6, 0, WEEK_DATA),
        (False, 6, 0, []),
        (True, 365, 365, [
            {'category': 'Без отзывов', 'completed_books': 1, 'avg_rating': None},
        ]),
    ],
    indirect=['reports_client'],
)
async def test_all_export_formats(reports_client, from_days, to_days, expected):
    params = dates(ago(from_days).date(), ago(to_days).date())
    json_response = await reports_client.get(URL + ANALYTICS, params=params)
    assert json_response.status_code == 200
    assert json_response.json() == expected
    csv_response = await reports_client.get(
        URL + ANALYTICS + '/csv', params=params
    )
    assert csv_response.status_code == 200
    assert csv_response.headers['content-type'].startswith('text/csv')
    assert 'filename=readings_by_category.csv' in csv_response.headers['content-disposition']
    assert csv_response.content.startswith(b'\xef\xbb\xbf')
    reader = csv.DictReader(StringIO(csv_response.content.decode('utf-8-sig')))
    assert reader.fieldnames == ['category', 'completed_books', 'avg_rating']
    rows = list(reader)
    assert [
        {
            'category': row['category'],
            'completed_books': int(row['completed_books']),
            'avg_rating': float(row['avg_rating']) if row['avg_rating'] else None,
        }
        for row in rows
    ] == expected

    excel = await reports_client.get(URL + ANALYTICS + '/excel', params=params)
    assert excel.status_code == 200
    assert excel.headers['content-type'] == (
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    assert 'filename=readings_by_category.xlsx' in excel.headers['content-disposition']
    assert read_xlsx(excel.content) == [
        ['category', 'completed_books', 'avg_rating'],
        *[
            [row['category'], row['completed_books'], row['avg_rating']]
            for row in expected
        ],
    ]


@pytest.mark.parametrize('suffix', ['', '/csv', '/excel'])
async def test_invalid_analytics_dates(reports_client, suffix):
    response = await reports_client.get(
        URL + ANALYTICS + suffix, params=dates(TODAY, ago(1).date())
    )
    assert response.status_code == 422


async def test_empty_date_range(reports_client):
    response = await reports_client.get(
        URL + ANALYTICS, params=dates(ago(50).date(), ago(40).date())
    )
    assert response.status_code == 200 and response.json() == []


async def test_reports_registered_in_swagger(reports_client):
    schema = (await reports_client.get('/openapi.json')).json()
    for endpoint in (
        '/dashboard/kpi', '/dashboard/reading-chart', '/dashboard/top-books',
        ANALYTICS, ANALYTICS + '/csv', ANALYTICS + '/excel',
        '/documents/invoice/{order_id}/pdf',
    ):
        assert 'get' in schema['paths'][URL + endpoint]

    for old_path in (
        '/dashboard/sales-chart', '/dashboard/top-products',
        '/analytics/sales-by-category',
        '/analytics/sales-by-category/csv',
        '/analytics/sales-by-category/excel',
    ):
        assert URL + old_path not in schema['paths']
