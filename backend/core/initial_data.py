import random
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import selectinload
from backend.core.db import AsyncSessionLocal
from backend.models.author import Author
from backend.models.category import Category
from backend.models.genre import Genre
from backend.models.book import Book
from backend.models.favorite import Favorite, ReadingStatus
from backend.models.reading_history import ReadingHistory
from backend.models.review import Review
from backend.models.user import User


async def create_initial_authors() -> None:
    authors_data = [
        {
            'full_name': 'Лев Толстой',
            'birth_year': 1828,
            'bio': 'Один из величайших писателей-романистов мира.',
        },
        {
            'full_name': 'Федор Достоевский',
            'birth_year': 1821,
            'bio': 'Классик русской литературы и один из лучших романистов мирового значения.',
        },
        {
            'full_name': 'Александр Пушкин',
            'birth_year': 1799,
            'bio': 'Великий русский поэт, драматург и прозаик.',
        },
        {
            'full_name': 'Михаил Булгаков',
            'birth_year': 1891,
            'bio': 'Русский писатель советского периода, драматург, филолог.',
        },
        {
            'full_name': 'Антон Чехов',
            'birth_year': 1860,
            'bio': 'Выдающийся русский писатель, драматург, классик мировой литературы.',
        },
        {
            'full_name': 'Джордж Оруэлл',
            'birth_year': 1903,
            'bio': 'Британский писатель и публицист, автор антиутопий.',
        },
        {
            'full_name': 'Эрнест Хемингуэй',
            'birth_year': 1899,
            'bio': 'Американский писатель, журналист, лауреат Нобелевской премии.',
        },
        {
            'full_name': 'Габриэль Гарсиа Маркес',
            'birth_year': 1927,
            'bio': 'Колумбийский писатель-прозаик, журналист, издатель и политический деятель.',
        },
        {
            'full_name': 'Франц Кафка',
            'birth_year': 1883,
            'bio': 'Один из крупнейших немецкоязычных писателей XX века.',
        },
        {
            'full_name': 'Рэй Брэдбери',
            'birth_year': 1920,
            'bio': 'Американский писатель, известный по роману «451 градус по Фаренгейту».',
        },
        {
            'full_name': 'Евгений Водолазкин',
            'birth_year': 1964,
            'bio': 'Российский писатель и литературовед.',
        },
        {
            'full_name': 'Людмила Улицкая',
            'birth_year': 1943,
            'bio': 'Российская писательница и сценарист.',
        },
        {
            'full_name': 'Гузель Яхина',
            'birth_year': 1977,
            'bio': 'Российская писательница.',
        },
        {
            'full_name': 'Стивен Хокинг',
            'birth_year': 1942,
            'bio': 'Английский физик-теоретик и популяризатор науки.',
        },
        {
            'full_name': 'Ричард Докинз',
            'birth_year': 1941,
            'bio': 'Английский этолог и популяризатор науки.',
        },
        {
            'full_name': 'Карл Саган',
            'birth_year': 1934,
            'bio': 'Американский астроном и популяризатор науки.',
        },
    ]

    async with AsyncSessionLocal() as session:
        for author_info in authors_data:
            result = await session.execute(
                select(Author).where(
                    Author.full_name == author_info['full_name']
                )
            )
            if not result.scalars().first():
                session.add(Author(**author_info))
        await session.commit()


async def create_initial_categories() -> None:
    categories_data = [
        {
            'name': 'Художественная литература',
            'description': 'Литературный род, использующий в качестве единственного материала слова языка.',
        },
        {
            'name': 'Научно-популярная',
            'description': 'Произведения о науке, научных достижениях и об учёных.',
        },
        {
            'name': 'Классика',
            'description': 'Произведения, считающиеся образцовыми для той или иной эпохи.',
        },
        {
            'name': 'Современная проза',
            'description': 'Литературные произведения, созданные в наши дни.',
        },
    ]

    async with AsyncSessionLocal() as session:
        for cat_info in categories_data:
            result = await session.execute(
                select(Category).where(Category.name == cat_info['name'])
            )
            if not result.scalars().first():
                session.add(Category(**cat_info))
        await session.commit()


async def create_initial_genres() -> None:
    genres_data = [
        {'name': 'Роман'},
        {'name': 'Драма'},
        {'name': 'Антиутопия'},
        {'name': 'Фантастика'},
        {'name': 'Детектив'},
    ]

    async with AsyncSessionLocal() as session:
        for genre_info in genres_data:
            result = await session.execute(
                select(Genre).where(Genre.name == genre_info['name'])
            )
            if not result.scalars().first():
                session.add(Genre(**genre_info))
        await session.commit()


async def create_initial_books() -> None:
    async with AsyncSessionLocal() as session:
        # Получаем авторов, жанры и категории для связей
        authors_result = await session.execute(select(Author))
        authors = {a.full_name: a for a in authors_result.scalars().all()}

        genres_result = await session.execute(select(Genre))
        genres = {g.name: g for g in genres_result.scalars().all()}

        categories_result = await session.execute(select(Category))
        categories = {c.name: c for c in categories_result.scalars().all()}

        books_data = [
            {
                'title': 'Война и мир',
                'pub_year': 1869,
                'author_name': 'Лев Толстой',
                'description': 'Роман-эпопея Льва Николаевича Толстого.',
                'genre_names': ['Роман'],
                'category_names': ['Классика', 'Художественная литература'],
            },
            {
                'title': 'Преступление и наказание',
                'pub_year': 1866,
                'author_name': 'Федор Достоевский',
                'description': 'Роман Фёдора Михайловича Достоевского.',
                'genre_names': ['Роман', 'Драма'],
                'category_names': ['Классика', 'Художественная литература'],
            },
            {
                'title': 'Евгений Онегин',
                'pub_year': 1833,
                'author_name': 'Александр Пушкин',
                'description': 'Роман в стихах Александра Сергеевича Пушкина.',
                'genre_names': ['Роман'],
                'category_names': ['Классика'],
            },
            {
                'title': 'Мастер и Маргарита',
                'pub_year': 1967,
                'author_name': 'Михаил Булгаков',
                'description': 'Роман Михаила Афанасьевича Булгакова.',
                'genre_names': ['Роман', 'Фантастика'],
                'category_names': ['Классика', 'Художественная литература'],
            },
            {
                'title': 'Палата №6',
                'pub_year': 1892,
                'author_name': 'Антон Чехов',
                'description': 'Повесть Антона Павловича Чехова.',
                'genre_names': ['Драма'],
                'category_names': ['Классика'],
            },
            {
                'title': '1984',
                'pub_year': 1949,
                'author_name': 'Джордж Оруэлл',
                'description': 'Роман-антиутопия Джорджа Оруэлла.',
                'genre_names': ['Роман', 'Антиутопия'],
                'category_names': ['Художественная литература'],
            },
            {
                'title': 'Старик и море',
                'pub_year': 1952,
                'author_name': 'Эрнест Хемингуэй',
                'description': 'Повесть Эрнеста Хемингуэя.',
                'genre_names': ['Драма'],
                'category_names': ['Художественная литература'],
            },
            {
                'title': 'Сто лет одиночества',
                'pub_year': 1967,
                'author_name': 'Габриэль Гарсиа Маркес',
                'description': 'Роман Габриэля Гарсиа Маркеса.',
                'genre_names': ['Роман'],
                'category_names': ['Художественная литература'],
            },
            {
                'title': 'Процесс',
                'pub_year': 1925,
                'author_name': 'Франц Кафка',
                'description': 'Роман Франца Кафки.',
                'genre_names': ['Роман', 'Драма'],
                'category_names': ['Классика'],
            },
            {
                'title': '451 градус по Фаренгейту',
                'pub_year': 1953,
                'author_name': 'Рэй Брэдбери',
                'description': 'Научно-фантастический роман-антиутопия Рэя Брэдбери.',
                'genre_names': ['Роман', 'Фантастика', 'Антиутопия'],
                'category_names': ['Художественная литература'],
            },
            {
                'title': 'Лавр',
                'pub_year': 2012,
                'author_name': 'Евгений Водолазкин',
                'description': 'Роман Евгения Водолазкина.',
                'genre_names': ['Роман'],
                'category_names': ['Современная проза'],
            },
            {
                'title': 'Казус Кукоцкого',
                'pub_year': 2001,
                'author_name': 'Людмила Улицкая',
                'description': 'Роман Людмилы Улицкой.',
                'genre_names': ['Роман'],
                'category_names': ['Современная проза'],
            },
            {
                'title': 'Зулейха открывает глаза',
                'pub_year': 2015,
                'author_name': 'Гузель Яхина',
                'description': 'Роман Гузель Яхиной.',
                'genre_names': ['Роман', 'Драма'],
                'category_names': ['Современная проза'],
            },
            {
                'title': 'Краткая история времени',
                'pub_year': 1988,
                'author_name': 'Стивен Хокинг',
                'description': 'Научно-популярная книга Стивена Хокинга.',
                'genre_names': [],
                'category_names': ['Научно-популярная'],
            },
            {
                'title': 'Эгоистичный ген',
                'pub_year': 1976,
                'author_name': 'Ричард Докинз',
                'description': 'Научно-популярная книга Ричарда Докинза.',
                'genre_names': [],
                'category_names': ['Научно-популярная'],
            },
            {
                'title': 'Космос',
                'pub_year': 1980,
                'author_name': 'Карл Саган',
                'description': 'Научно-популярная книга Карла Сагана.',
                'genre_names': [],
                'category_names': ['Научно-популярная'],
            },
        ]

        for book_info in books_data:
            # Ищем книгу, включая загрузку текущих жанров и категорий
            result = await session.execute(
                select(Book)
                .where(Book.title == book_info['title'])
                .options(
                    selectinload(Book.genres), selectinload(Book.categories)
                )
            )
            book = result.scalars().first()

            author_name = book_info.pop('author_name')
            genre_names = book_info.pop('genre_names')
            category_names = book_info.pop('category_names')

            if not book:
                author = authors.get(author_name)
                if author:
                    book = Book(**book_info, author_id=author.id)
                    session.add(book)

            if book:
                # Обновляем жанры, если их нет
                current_genre_names = {g.name for g in book.genres}
                for g_name in genre_names:
                    if g_name in genres and g_name not in current_genre_names:
                        book.genres.append(genres[g_name])

                # Обновляем категории, если их нет
                current_cat_names = {c.name for c in book.categories}
                for c_name in category_names:
                    if (
                        c_name in categories
                        and c_name not in current_cat_names
                    ):
                        book.categories.append(categories[c_name])

        await session.commit()


async def create_initial_favorites() -> None:
    favorites_data = [
        {
            'title': '1984',
            'username': 'user',
            'is_read': True,
        },
        {
            'title': '1984',
            'username': 'reader1',
            'is_read': True,
        },
        {
            'title': '1984',
            'username': 'reader2',
            'is_read': True,
        },
        {
            'title': '1984',
            'username': 'reader3',
            'is_read': False,
        },
        {
            'title': '1984',
            'username': 'reader4',
            'is_read': True,
        },
        {
            'title': '1984',
            'username': 'reader5',
            'is_read': False,
        },
        {
            'title': 'Мастер и Маргарита',
            'username': 'user',
            'is_read': True,
        },
        {
            'title': 'Мастер и Маргарита',
            'username': 'reader1',
            'is_read': False,
        },
        {
            'title': 'Мастер и Маргарита',
            'username': 'reader2',
            'is_read': True,
        },
        {
            'title': 'Мастер и Маргарита',
            'username': 'reader3',
            'is_read': True,
        },
        {
            'title': 'Мастер и Маргарита',
            'username': 'reader6',
            'is_read': False,
        },
        {
            'title': 'Война и мир',
            'username': 'reader1',
            'is_read': True,
        },
        {
            'title': 'Война и мир',
            'username': 'reader3',
            'is_read': False,
        },
        {
            'title': 'Война и мир',
            'username': 'reader4',
            'is_read': False,
        },
        {
            'title': 'Война и мир',
            'username': 'reader5',
            'is_read': True,
        },
        {
            'title': '451 градус по Фаренгейту',
            'username': 'reader2',
            'is_read': True,
        },
        {
            'title': '451 градус по Фаренгейту',
            'username': 'reader4',
            'is_read': True,
        },
        {
            'title': '451 градус по Фаренгейту',
            'username': 'reader6',
            'is_read': False,
        },
        {
            'title': 'Преступление и наказание',
            'username': 'user',
            'is_read': False,
        },
        {
            'title': 'Преступление и наказание',
            'username': 'reader5',
            'is_read': True,
        },
        {
            'title': 'Сто лет одиночества',
            'username': 'reader6',
            'is_read': True,
        },
        {
            'title': 'Лавр',
            'username': 'user',
            'is_read': True,
        },
        {
            'title': 'Лавр',
            'username': 'reader1',
            'is_read': True,
        },
        {
            'title': 'Лавр',
            'username': 'reader3',
            'is_read': True,
        },
        {
            'title': 'Лавр',
            'username': 'reader4',
            'is_read': True,
        },
        {
            'title': 'Казус Кукоцкого',
            'username': 'reader2',
            'is_read': True,
        },
        {
            'title': 'Казус Кукоцкого',
            'username': 'reader5',
            'is_read': True,
        },
        {
            'title': 'Зулейха открывает глаза',
            'username': 'reader1',
            'is_read': True,
        },
        {
            'title': 'Зулейха открывает глаза',
            'username': 'reader6',
            'is_read': True,
        },
        {
            'title': 'Краткая история времени',
            'username': 'user',
            'is_read': True,
        },
        {
            'title': 'Краткая история времени',
            'username': 'reader2',
            'is_read': True,
        },
        {
            'title': 'Краткая история времени',
            'username': 'reader3',
            'is_read': True,
        },
        {
            'title': 'Краткая история времени',
            'username': 'reader4',
            'is_read': True,
        },
        {
            'title': 'Эгоистичный ген',
            'username': 'reader1',
            'is_read': True,
        },
        {
            'title': 'Эгоистичный ген',
            'username': 'reader5',
            'is_read': True,
        },
        {
            'title': 'Космос',
            'username': 'reader4',
            'is_read': True,
        },
    ]

    async with AsyncSessionLocal() as session:
        users_result = await session.execute(select(User))
        users = {u.username: u for u in users_result.scalars().all()}

        books_result = await session.execute(select(Book))
        books = {b.title: b for b in books_result.scalars().all()}

        for favorite_info in favorites_data:
            book = books.get(favorite_info['title'])
            user = users.get(favorite_info['username'])
            if book is None or user is None:
                continue
            result = await session.execute(
                select(Favorite).where(
                    Favorite.user_id == user.id,
                    Favorite.book_id == book.id,
                )
            )
            if not result.scalars().first():
                session.add(
                    Favorite(
                        user_id=user.id,
                        book_id=book.id,
                        is_read=favorite_info['is_read'],
                        status=(
                            ReadingStatus.READ
                            if favorite_info['is_read']
                            else ReadingStatus.WANT
                        ),
                    )
                )
        await session.commit()


def random_date_this_year(now: datetime) -> datetime:
    """Случайный момент с 1 января текущего года до now (UTC)."""
    start = datetime(now.year, 1, 1, tzinfo=timezone.utc)
    return start + (now - start) * random.random()


async def create_initial_reading_history() -> None:
    history_data = [
        {
            'title': '1984',
            'username': 'user',
            'days_ago': 1,
        },
        {
            'title': '1984',
            'username': 'reader1',
            'days_ago': 9,
        },
        {
            'title': '1984',
            'username': 'reader2',
            'days_ago': 33,
        },
        {
            'title': '1984',
            'username': 'reader4',
            'days_ago': 3,
        },
        {
            'title': 'Мастер и Маргарита',
            'username': 'user',
            'days_ago': 16,
        },
        {
            'title': 'Мастер и Маргарита',
            'username': 'reader2',
            'days_ago': 55,
        },
        {
            'title': 'Мастер и Маргарита',
            'username': 'reader3',
            'days_ago': 6,
        },
        {
            'title': 'Война и мир',
            'username': 'reader1',
            'days_ago': 25,
        },
        {
            'title': 'Война и мир',
            'username': 'reader5',
            'days_ago': 2,
        },
        {
            'title': '451 градус по Фаренгейту',
            'username': 'reader2',
            'days_ago': 12,
        },
        {
            'title': '451 градус по Фаренгейту',
            'username': 'reader4',
            'days_ago': 41,
        },
        {
            'title': 'Преступление и наказание',
            'username': 'reader5',
            'days_ago': 5,
        },
        {
            'title': 'Сто лет одиночества',
            'username': 'reader6',
            'days_ago': 4,
        },
        {
            'title': 'Лавр',
            'username': 'user',
            'days_ago': 8,
        },
        {
            'title': 'Лавр',
            'username': 'reader1',
            'days_ago': 14,
        },
        {
            'title': 'Лавр',
            'username': 'reader3',
            'days_ago': 10,
        },
        {
            'title': 'Лавр',
            'username': 'reader4',
            'days_ago': 22,
        },
        {
            'title': 'Казус Кукоцкого',
            'username': 'reader2',
            'days_ago': 28,
        },
        {
            'title': 'Казус Кукоцкого',
            'username': 'reader5',
            'days_ago': 11,
        },
        {
            'title': 'Зулейха открывает глаза',
            'username': 'reader1',
            'days_ago': 36,
        },
        {
            'title': 'Зулейха открывает глаза',
            'username': 'reader6',
            'days_ago': 1,
        },
        {
            'title': 'Краткая история времени',
            'username': 'user',
            'days_ago': 30,
        },
        {
            'title': 'Краткая история времени',
            'username': 'reader2',
            'days_ago': 5,
        },
        {
            'title': 'Краткая история времени',
            'username': 'reader3',
            'days_ago': 3,
        },
        {
            'title': 'Краткая история времени',
            'username': 'reader4',
            'days_ago': 18,
        },
        {
            'title': 'Эгоистичный ген',
            'username': 'reader1',
            'days_ago': 48,
        },
        {
            'title': 'Эгоистичный ген',
            'username': 'reader5',
            'days_ago': 15,
        },
        {
            'title': 'Космос',
            'username': 'reader4',
            'days_ago': 52,
        },
    ]
    now = datetime.now(timezone.utc)
    days_ago = {
        (item['username'], item['title']): item['days_ago']
        for item in history_data
    }

    async with AsyncSessionLocal() as session:
        # Все прочитанные записи без события «прочитано» в истории.
        # Поиск по favorite.id: событие получит каждая запись, даже если
        # в каталоге окажутся книги с одинаковым названием.
        has_read_event = (
            select(ReadingHistory.id)
            .where(
                ReadingHistory.favorite_id == Favorite.id,
                ReadingHistory.to_status == ReadingStatus.READ,
            )
            .exists()
        )
        result = await session.execute(
            select(Favorite, User.username, Book.title)
            .join(Favorite.user)
            .join(Favorite.book)
            .where(Favorite.status == ReadingStatus.READ, ~has_read_event)
            .order_by(Favorite.id)
            .with_for_update(of=Favorite)
        )
        for favorite, username, title in result.all():
            known_days = days_ago.get((username, title))
            changed_at = (
                now - timedelta(days=known_days)
                if known_days is not None
                else random_date_this_year(now)
            )
            session.add(
                ReadingHistory(
                    favorite_id=favorite.id,
                    user_id=favorite.user_id,
                    book_id=favorite.book_id,
                    from_status=ReadingStatus.WANT,
                    to_status=ReadingStatus.READ,
                    changed_at=changed_at,
                )
            )
            await session.execute(
                update(Book)
                .where(Book.id == favorite.book_id)
                .values(read_count=Book.read_count + 1)
            )
        await session.commit()


async def create_initial_reviews() -> None:
    reviews_data = [
        {
            'title': '1984',
            'username': 'user',
            'rating': 5,
            'text': 'Пугающе актуально.',
        },
        {
            'title': '1984',
            'username': 'reader1',
            'rating': 5,
            'text': None,
        },
        {
            'title': '1984',
            'username': 'reader2',
            'rating': 4,
            'text': 'Тяжело, но сильно.',
        },
        {
            'title': 'Мастер и Маргарита',
            'username': 'user',
            'rating': 5,
            'text': 'Любимая книга.',
        },
        {
            'title': 'Мастер и Маргарита',
            'username': 'reader3',
            'rating': 4,
            'text': None,
        },
        {
            'title': 'Война и мир',
            'username': 'reader1',
            'rating': 4,
            'text': 'Долго, но того стоит.',
        },
        {
            'title': 'Война и мир',
            'username': 'reader5',
            'rating': 3,
            'text': None,
        },
        {
            'title': '451 градус по Фаренгейту',
            'username': 'reader2',
            'rating': 5,
            'text': None,
        },
        {
            'title': 'Преступление и наказание',
            'username': 'reader5',
            'rating': 4,
            'text': 'Классика.',
        },
        {
            'title': 'Сто лет одиночества',
            'username': 'reader6',
            'rating': 3,
            'text': 'Запуталась в именах.',
        },
        {
            'title': 'Лавр',
            'username': 'reader1',
            'rating': 5,
            'text': 'Необычный язык, очень понравилось.',
        },
        {
            'title': 'Казус Кукоцкого',
            'username': 'reader2',
            'rating': 4,
            'text': 'Сильная семейная история.',
        },
        {
            'title': 'Зулейха открывает глаза',
            'username': 'reader6',
            'rating': 5,
            'text': 'Прочитала за два вечера.',
        },
        {
            'title': 'Краткая история времени',
            'username': 'reader4',
            'rating': 5,
            'text': 'Сложное объяснено просто.',
        },
        {
            'title': 'Эгоистичный ген',
            'username': 'reader5',
            'rating': 4,
            'text': 'Интересно, но местами сложно.',
        },
        {
            'title': 'Космос',
            'username': 'reader4',
            'rating': 4,
            'text': 'Захотелось узнать об астрономии больше.',
        },
    ]

    async with AsyncSessionLocal() as session:
        users_result = await session.execute(select(User))
        users = {u.username: u for u in users_result.scalars().all()}

        books_result = await session.execute(select(Book))
        books = {b.title: b for b in books_result.scalars().all()}

        for review_info in reviews_data:
            book = books.get(review_info['title'])
            user = users.get(review_info['username'])
            if book is None or user is None:
                continue
            result = await session.execute(
                select(Review).where(
                    Review.user_id == user.id, Review.book_id == book.id
                )
            )
            if not result.scalars().first():
                session.add(
                    Review(
                        rating=review_info['rating'],
                        text=review_info['text'],
                        book_id=book.id,
                        user_id=user.id,
                    )
                )
        await session.commit()


async def create_initial_data() -> None:
    await create_initial_authors()
    await create_initial_categories()
    await create_initial_genres()
    await create_initial_books()
    await create_initial_favorites()
    await create_initial_reading_history()
    await create_initial_reviews()
