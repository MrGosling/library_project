# План доработки: PDF-документ о дочитанной книге (invoice)

> Файл предназначен для продолжения работы в любой момент, в том числе другим агентом.
> Все решения в разделе «Решения» утверждены пользователем (2026-12-29). Можно приступать к реализации.
> По мере выполнения отмечайте шаги в разделе «Чек-лист» (`[ ]` → `[x]`).

## 1. Исходные требования

1. Создать HTML-шаблон `invoice.html` — документ об одной дочитанной книге:
   - номер записи;
   - читатель;
   - книга и автор;
   - дата, когда дочитал;
   - средняя оценка книги (вместо суммы), а если отзывов нет — «оценок пока нет».
2. Создать `DocumentService` с методом `generate_invoice_pdf(order_id)`, где `order_id` — номер записи в истории чтения. Подходят только записи о дочитанных книгах.
3. Создать эндпоинт `GET /reports/documents/invoice/{order_id}/pdf`.
4. Проверить генерацию PDF для разных дочитанных книг.

## 2. Текущее состояние проекта (факты)

| Что | Где | Состояние |
|---|---|---|
| «История чтения» | `backend/models/favorite.py` | Отдельной сущности нет. Ближайший аналог — `favorite` (`id`, `user_id`, `book_id`, `is_read`) |
| Дата прочтения | `favorite` | **Отсутствует**. Есть только флаг `is_read` (bool), нет ни `read_at`, ни `updated_at` |
| Отметка прочитанного | `backend/api/v1/endpoints/favorites.py:42` (`PATCH /favorites/{id}`) | Меняет только `is_read` |
| Оценки | `backend/models/review.py` | `rating` 1..5, один отзыв на пару (user, book) |
| Автор книги | `book.author_id` → `author.full_name` | Есть |
| Читатель | `user.username`, `first_name`, `last_name` | Есть (имя/фамилия необязательны) |
| Роутер `/reports` | `backend/api/v1/endpoints/__init__.py` | **Отсутствует** |
| Шаблоны HTML / Jinja2 | `backend/` | Каталога `templates` нет; `jinja2` установлен только транзитивно (через fastapi), в `requirements.txt` не указан |
| Библиотека PDF | `requirements.txt` | **Отсутствует** |
| Docker-образ | `Dockerfile` (`python:3.11-slim`) | Нет системных библиотек для рендеринга PDF и шрифтов с кириллицей |
| Приватность избранного | `tests/test_route_permissions.py` | Тестами зафиксировано: избранное приватно **даже для администратора** |
| Тестовые данные | `backend/core/initial_data.py` | Создаются записи `favorite` с `is_read=True`, но без даты |
| Тесты | `tests/` | `FakeSession` + `dependency_overrides`, без реальной БД |
| Базовый префикс API | `backend/api/routers.py`, `v1/routers.py` | `/api/v1` |

## 3. Противоречия и разрывы

| № | Проблема | Суть |
|---|---|---|
| П1 | Терминология «invoice / order / сумма» | Требование использует термины интернет-магазина (счёт, заказ, сумма), а в проекте — библиотека. Это наследие шаблона задания. Названия (`invoice.html`, `order_id`, путь эндпоинта) нужно сохранить как в требовании, но семантика — «документ о прочтении» |
| П2 | «История чтения» не существует | Нет отдельной таблицы истории. `order_id` придётся сопоставить с `favorite.id` |
| П3 | **Нет даты прочтения** | Обязательное поле документа «дата, когда дочитал» отсутствует в схеме. Нужна миграция |
| П4 | Существующие прочитанные записи без даты | После добавления колонки у старых записей и у сида (`initial_data.py`) дата будет `NULL` |
| П5 | «Средняя оценка книги» неоднозначна | Средняя по всем отзывам книги или оценка конкретного читателя? Формулировка «книги (вместо суммы)» указывает на среднее по всем отзывам |
| П6 | Права доступа не указаны | Кто может скачать документ? Существующие тесты требуют приватности избранного даже от администратора — доступ админа к чужому документу противоречил бы этому правилу |
| П7 | Путь эндпоинта | В требовании `/reports/documents/...`, но весь API живёт под `/api/v1`. Итоговый путь: `/api/v1/reports/documents/invoice/{order_id}/pdf` |
| П8 | Код ответа для «не дочитанной» записи | Не указан: 404, 409 или 422 |
| П9 | Генерация PDF и кириллица | Документ на русском; без шрифта с кириллицей в контейнере PDF выведет «квадраты». WeasyPrint требует системные библиотеки (Pango) в образе |
| П10 | Снятие отметки «прочитано» | Если читатель снимает `is_read`, что делать с датой? |
| П11 | «Проверить для разных книг» | Тесты проекта работают на `FakeSession`; нужно определить, что считается проверкой — автотесты и/или ручная генерация в Docker |
| П12 | Фронтенд | Требование не упоминает кнопку скачивания. Сейчас на фронте даже нет отметки «прочитано» (см. `ALL_FUNC.md`, п. 9.3) |

## 4. Решения (утверждены)

| № | Решение | Статус |
|---|---|---|
| Р1 (П1, П2) | `order_id` = `favorite.id`. Имена `invoice.html`, `generate_invoice_pdf`, `order_id` и путь — как в требовании. Заголовок документа — «Документ о прочтении книги» | Принято |
| Р2 (П3) | Новая миграция: `favorite.read_at` — `DateTime(timezone=True)`, nullable | **Утверждено** |
| Р3 (П4) | Даты для существующих записей задаёт сид `create_initial_favorites` (`backend/core/initial_data.py`): **случайная дата в прошлом в пределах текущего года** (с 1 января текущего года до текущего момента). Применяется при следующем запуске приложения. Миграция данные не заполняет. Если запись не из сида и `read_at IS NULL` — в документе «дата не указана» | **Утверждено** |
| Р4 (П5) | `AVG(review.rating)` по всем отзывам книги, округление до 1 знака, с числом отзывов (например, «4.3 из 5 (отзывов: 3)»); при отсутствии — «оценок пока нет» | **Утверждено** |
| Р5 (П6) | Доступ только владельцу записи; чужая или несуществующая запись → 404 (как в `favorites`). Администратор чужие документы не получает | **Утверждено** |
| Р6 (П7) | Новый роутер `reports.py`, префикс `/reports`; итоговый путь `/api/v1/reports/documents/invoice/{order_id}/pdf` | Принято |
| Р7 (П8) | Запись не дочитана → **409 Conflict** (`ConflictError`, «Документ доступен только для дочитанных книг») | **Утверждено** |
| Р8 (П9) | **WeasyPrint** + Jinja2. В `Dockerfile` добавить `libpango-1.0-0 libpangoft2-1.0-0 fonts-dejavu-core`. Шрифт в CSS: `DejaVu Sans` | **Утверждено** |
| Р9 (П10) | `read_at` фиксируется один раз и **никогда не сбрасывается**. `PATCH /favorites/{id}` и `POST /favorites/` с `is_read=true` ставят `read_at = now()`, **только если `read_at IS NULL`**. Снятие отметки (true→false) меняет только `is_read`, `read_at` сохраняется. Повторная отметка после снятия сохраняет исходную дату. Документ для записи с `is_read=false` по-прежнему недоступен (409), а после повторной отметки показывает исходную дату — документ стабилен | **Утверждено** |
| Р10 (П11) | Автотесты (сервис + эндпоинт) и ручная проверка PDF для 3+ разных книг в Docker | Принято |
| Р11 (П12) | **Фронтенд входит в задачу**: на странице «Избранное» добавить отметку «прочитано» (сейчас её нет) и кнопку «Скачать документ (PDF)» для дочитанных записей | **Утверждено** |
| Р12 | Добавить запрос в `postman/library_api.postman_collection.json` | Принято |

## 5. Целевая структура изменений

```
backend/
  templates/
    invoice.html                      # новый: Jinja2-шаблон
  services/
    document.py                       # новый: DocumentService
  api/v1/endpoints/
    reports.py                        # новый: роутер /reports
    __init__.py                       # подключить reports router
    favorites.py                      # PATCH/POST: однократное заполнение read_at
  models/favorite.py                  # поле read_at
  schemas/favorite.py                 # read_at в FavoriteRead
  core/initial_data.py                # create_initial_favorites: случайные read_at
frontend/src/
  services/favorites.ts               # markRead (PATCH), downloadInvoice (GET blob)
  pages/Favorites.tsx                 # отметка «прочитано», кнопка «Скачать PDF»
  types.ts                            # Favorite.read_at
  test/Favorites*.test.tsx            # тесты новых действий
alembic/versions/<rev>_add_read_at_to_favorite.py   # новая миграция
requirements.txt                      # weasyprint, jinja2 (явно)
Dockerfile                            # системные библиотеки + шрифты
tests/
  test_documents.py                   # новые тесты
  test_favorites.py                   # проверки read_at
postman/library_api.postman_collection.json
ALL_FUNC.md, README.md                # документация эндпоинта
```

## 6. Детальные шаги

### Шаг 1. Модель и миграция
1. `backend/models/favorite.py`: добавить
   `read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)`.
2. `backend/schemas/favorite.py`: добавить `read_at: datetime | None = None` в `FavoriteRead` (только чтение, клиент не задаёт).
3. Сгенерировать миграцию локально (см. раздел 8) и проверить: должна содержать только `add_column('favorite', 'read_at')` и `drop_column` в `downgrade`.
4. Если выбран вариант заполнения в миграции (Р3, альтернатива): `UPDATE favorite SET read_at = now() WHERE is_read`.

### Шаг 2. Логика отметки прочтения
1. `favorites.py`, `update_favorite` и `create_favorite`: реализовать правила Р9.
2. Обновить `tests/test_favorites.py`:
   - false→true: `read_at` установлен;
   - true→false: `is_read=false`, `read_at` **не изменился**;
   - false→true после снятия: `read_at` равен исходной дате;
   - `POST` с `is_read=true`: `read_at` установлен; с `is_read=false`: `read_at is None`.

**Известное ограничение (принято):** `favorite` используется как история чтения. Удаление записи из избранного (`DELETE /favorites/{id}`) или каскадное удаление книги/пользователя удаляет запись, и документ с этим `order_id` больше не сформировать (404). Повторное прочтение той же книги не фиксируется (`UniqueConstraint(user_id, book_id)`).

### Шаг 3. Сид: даты прочтения (`create_initial_favorites`)
Файл: `backend/core/initial_data.py`, функция `create_initial_favorites` (≈ строка 263).

Особенность: сейчас функция добавляет запись **только если её ещё нет**. Существующие строки в БД при повторном запуске не трогаются, поэтому одной генерации даты при создании недостаточно.

Изменения:
1. Добавить вспомогательную функцию:
   ```python
   def random_read_date_this_year() -> datetime:
       now = datetime.now(timezone.utc)
       start = datetime(now.year, 1, 1, tzinfo=timezone.utc)
       return start + (now - start) * random.random()
   ```
2. При создании новой записи с `is_read=True` — передавать `read_at=random_read_date_this_year()`; при `is_read=False` — `read_at=None`.
3. Для **уже существующей** записи: если `is_read=True` и `read_at is None` — проставить `read_at=random_read_date_this_year()`. Если дата уже есть — не менять (идемпотентность: даты не «прыгают» при каждом рестарте).
4. Порядок запуска: `entrypoint.sh` сначала применяет миграции (`alembic upgrade head`), затем стартует приложение и `init_db()` — колонка `read_at` к этому моменту уже существует.

### Шаг 4. Зависимости и Docker
1. `requirements.txt`: `weasyprint` (зафиксировать версию), `jinja2` (явно).
2. `Dockerfile`: в `apt-get install` добавить `libpango-1.0-0 libpangoft2-1.0-0 fonts-dejavu-core`.
3. Локально: `uv pip install --python .venv/bin/python -r requirements.txt`. Для локального запуска WeasyPrint на хосте нужны те же системные пакеты; если их нет — проверять в Docker.

### Шаг 5. Шаблон `backend/templates/invoice.html`
- Jinja2, `<meta charset="utf-8">`, встроенный CSS, шрифт `DejaVu Sans`, формат A4 (`@page { size: A4; margin: 2cm; }`).
- Поля контекста:
  - `record_id` — номер записи;
  - `reader_name` — «Имя Фамилия», иначе `username`;
  - `book_title`, `author_name`;
  - `read_at` — строка `ДД.ММ.ГГГГ` или «дата не указана»;
  - `avg_rating` — строка, например «4.3 из 5 (отзывов: 3)», или «оценок пока нет»;
  - `generated_at` — дата формирования документа.
- Все значения экранируются (autoescape включён).

### Шаг 6. `backend/services/document.py` — `DocumentService`
```python
class DocumentService:
    def __init__(self, session: AsyncSession): ...
    async def generate_invoice_pdf(self, order_id: int, user: User) -> bytes: ...
```
Логика:
1. Загрузить `Favorite` по `order_id` с `selectinload(Favorite.user)`, `selectinload(Favorite.book).selectinload(Book.author)`.
2. Нет записи или `favorite.user_id != user.id` → `NotFoundError` (Р5).
3. `favorite.is_read is False` → `ConflictError` (Р7).
4. `SELECT AVG(rating), COUNT(*) FROM review WHERE book_id = :book_id`.
5. Собрать контекст (отдельный метод `build_invoice_context` — тестируется без PDF).
6. Рендер Jinja2 (`Environment(loader=FileSystemLoader(<backend/templates>), autoescape=True)`).
7. `weasyprint.HTML(string=html).write_pdf()` — синхронный и CPU-ёмкий, выполнять через `await asyncio.to_thread(...)`, чтобы не блокировать event loop.

Примечание: сигнатура из требования — `generate_invoice_pdf(order_id)`; пользователь передаётся вторым параметром для проверки владельца. Если нужно строго один параметр — передавать пользователя в конструктор сервиса.

### Шаг 7. Эндпоинт `backend/api/v1/endpoints/reports.py`
```
GET /reports/documents/invoice/{order_id}/pdf
```
- Зависимости: `get_current_user`, `get_async_session`.
- Ответ: `Response(content=pdf, media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="invoice_{order_id}.pdf"'})`.
- OpenAPI: `responses={200: {"content": {"application/pdf": {}}}, 401, 404, 409}`.
- Подключить в `backend/api/v1/endpoints/__init__.py` с префиксом `/reports`, тег `Reports`.

### Шаг 8. Тесты `tests/test_documents.py`
1. Контекст: книга с несколькими отзывами → среднее с округлением; без отзывов → «оценок пока нет»; `read_at = NULL` → «дата не указана»; читатель без имени → `username`.
2. Эндпоинт (`dependency_overrides`, рендер PDF реальный или замоканный):
   - дочитанная запись → 200, `application/pdf`, тело начинается с `%PDF`;
   - разные книги (минимум 2–3) → разные документы;
   - недочитанная → 409;
   - чужая запись → 404;
   - несуществующая → 404;
   - без токена → 401.
3. Если WeasyPrint недоступен в окружении тестов — помечать PDF-тесты `pytest.importorskip("weasyprint")`.

### Шаг 9. Ручная проверка в Docker
```bash
docker compose up -d --build db backend
TOKEN=$(curl -s -X POST localhost:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"reader1@example.com","password":"reader_password"}' | jq -r .access_token)
curl -s localhost:8000/api/v1/favorites/ -H "Authorization: Bearer $TOKEN"   # найти записи с is_read=true
curl -s -o /tmp/invoice_<id>.pdf -w '%{http_code}\n' \
  localhost:8000/api/v1/reports/documents/invoice/<id>/pdf -H "Authorization: Bearer $TOKEN"
```
Проверить 3+ разных книги (с отзывами и без), открыть PDF: кириллица читается, поля заполнены.

### Шаг 10. Фронтенд
1. `frontend/src/types.ts`: в `Favorite` добавить `read_at: string | null`.
2. `frontend/src/services/favorites.ts`:
   - `markFavoriteRead(id, isRead)` → `PATCH /favorites/{id}` с `{ is_read }`;
   - `downloadInvoice(id)` → `GET /reports/documents/invoice/{id}/pdf` с `responseType: 'blob'`; сохранить файл через `URL.createObjectURL` + временную ссылку `<a download="invoice_{id}.pdf">`, затем `URL.revokeObjectURL`. Скачивание через axios (а не прямую ссылку), потому что нужен заголовок `Authorization`.
3. `frontend/src/pages/Favorites.tsx`:
   - переключатель/кнопка «Отметить прочитанной» / «Снять отметку»;
   - для `is_read=true`: дата прочтения и кнопка «Скачать документ (PDF)»;
   - ошибки (409/404) — через `NotificationContext`, текст из `getErrorMessage`. Для blob-ответа с ошибкой тело приходит как `Blob` — распарсить JSON перед показом.
4. Тесты (Vitest + RTL) в `frontend/src/test/`: отображение кнопки только для дочитанных, вызов `PATCH`, вызов скачивания.
5. Проверка: `npm run lint`, `npm test`.

### Шаг 11. Документация
- `ALL_FUNC.md`: эндпоинт отчётов, поле `read_at`; убрать из «Несоответствий» пункт про отсутствие отметки «прочитано» на фронтенде.
- `README.md`: описание эндпоинта.
- Postman: запрос `Reports / Invoice PDF`.

## 7. Чек-лист

- [x] Решения утверждены пользователем
- [ ] Шаг 1. Модель `read_at` + схема + миграция
- [ ] Шаг 2. Логика `read_at` в `PATCH`/`POST /favorites` + тесты
- [ ] Шаг 3. Сид `create_initial_favorites`: случайные даты текущего года, дозаполнение существующих записей
- [ ] Шаг 4. Зависимости и Dockerfile
- [ ] Шаг 5. Шаблон `invoice.html`
- [ ] Шаг 6. `DocumentService`
- [ ] Шаг 7. Эндпоинт и регистрация роутера
- [ ] Шаг 8. Автотесты backend проходят (`pytest`)
- [ ] Шаг 9. Ручная проверка PDF для 3+ книг в Docker
- [ ] Шаг 10. Фронтенд: отметка «прочитано» и кнопка «Скачать PDF» + тесты
- [ ] Шаг 11. Документация и Postman

## 8. Справка по окружению

- Локальное окружение: `.venv` (Python 3.11, создано через `uv`).
- Локальные команды Alembic (хост `db` недоступен вне Docker, нужен `localhost`):
  ```bash
  source .venv/bin/activate
  set -a && source .env && set +a
  export DATABASE_URL="postgresql+asyncpg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@localhost:${POSTGRES_PORT}/${POSTGRES_DB}"
  alembic revision --autogenerate -m "add read_at to favorite"
  alembic upgrade head
  ```
- В Docker: `docker compose run --rm backend alembic ...` (миграции также применяются при старте через `entrypoint.sh`).
- Тесты: `pytest` из `.venv`.
- Тестовые учётные записи сида: `reader1..6@example.com` / `reader_password`.
