# План доработки: PDF «Запись читательского дневника» (invoice) — версия 2

> Файл предназначен для продолжения работы в любой момент, в том числе другим агентом.
> **Версия 2 (2026-12-29)** — план перестроен под схему БД из `master`: статусы чтения (`favorite.status`) и журнал `reading_history` (миграция `a3c9d1e7b2f4`).
> Первая реализация (на поле `favorite.read_at`) сохранена в ветке `MRGosling_bak` — оттуда переносятся шаблон, сервис, эндпоинт, фронтенд и тесты с адаптацией (см. раздел 6).
> Все решения в разделе 4 утверждены пользователем. По мере выполнения отмечайте шаги в разделе 7 (`[ ]` → `[x]`).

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

## 2. Текущее состояние проекта (ветка `MrGosling` после слияния `master`, коммит `4decfed`)

| Что | Где | Состояние |
|---|---|---|
| Статус чтения | `backend/models/favorite.py` | `favorite.status`: `want` / `reading` / `read` / `abandoned` (enum `readingstatus`). `is_read` сохранён для фронта и синхронизируется со статусом. `version_id` — оптимистичная блокировка |
| **История чтения** | `backend/models/reading_history.py` | Таблица `reading_history`: `id`, `favorite_id`, `user_id`, `book_id`, `from_status`, `to_status`, `changed_at` (server_default `now()`). FK с `ON DELETE CASCADE` |
| Смена статуса | `backend/services/reading_status.py` (`change_reading_status`) | Проверка переходов `ALLOWED_TRANSITIONS`, запись в историю, `book.read_count += 1` при переходе в `read`, повтор при конфликте версий (409 после 3 попыток), уведомление в фоне |
| Разрешённые переходы | там же | `want → reading/read/abandoned`, `reading → read/abandoned`, `read → reading`, `abandoned → reading/want`. Недопустимый — 422 (`InvalidStatusTransitionError`) |
| Эндпоинты | `backend/api/v1/endpoints/favorites.py` | `PATCH /favorites/{id}/status`, `GET /favorites/{id}/history`, старый `PATCH /favorites/{id}` (`is_read` → `read`/`want` через сервис) |
| `POST /favorites/` | там же | При `is_read=true` ставит `status=read`, **но не пишет событие в историю и не увеличивает `read_count`** |
| Сид | `backend/core/initial_data.py` | `create_initial_favorites` (36 записей, 28 в статусе `read`), `create_initial_reading_history` (28 событий `want → read` с `days_ago`) |
| Фронтенд | `frontend/src` | Статусы и история **не используются**: `Favorite` в `types.ts` содержит только `is_read`; `services/favorites.ts` — только get/add/remove; `pages/Favorites.tsx` — бейдж «Прочитано/Не прочитано» и «Удалить» |
| Документы / PDF | — | Отсутствуют (`reports.py`, `document.py`, `templates/`, WeasyPrint, Pango в Dockerfile — только в `MRGosling_bak`) |
| Приватность | `tests/test_route_permissions.py` | Избранное приватно даже для администратора |
| Тесты backend | `tests/` | 318 passed. Есть `test_reading_status.py`, `test_reading_status_race.py` |

## 3. Противоречия и разрывы

| № | Проблема | Суть |
|---|---|---|
| П1 | Терминология «invoice / order / сумма» | Термины магазина. Имена (`invoice.html`, `order_id`, путь) сохраняем; заголовок — «Запись читательского дневника» |
| П2 | Что такое `order_id` | Теперь есть настоящая история чтения — `reading_history`. Требование говорит «номер записи в истории чтения» — это `reading_history.id` |
| П3 | Дата прочтения | Отдельное поле `read_at` больше не нужно: дата — `reading_history.changed_at` события с `to_status = 'read'` |
| П4 | Повторное прочтение | Переход `read → reading → read` даёт несколько событий `read` для одной книги. Каждое — отдельный документ |
| П5 | Документ после смены статуса | Книгу дочитали, затем вернули в `reading`. Документ о прошлом прочтении должен остаться доступным: событие уже произошло |
| П6 | **Прочитанные книги без события в истории** | В БД 36 записей `read`, событий `read` — у 32. Для 4 записей документ получить нельзя. Причина — см. П7. Дополнительно `POST /favorites/` с `is_read=true` не пишет историю |
| П7 | **Гонка сида: дубли книг** | 4 воркера uvicorn одновременно выполняют `init_db()` при старте. `create_initial_books` ищет книгу по `title` без блокировки и без уникального ограничения → книги «Лавр», «Казус Кукоцкого», «Зулейха открывает глаза», «Космос», «Эгоистичный ген», «Краткая история времени» созданы 3–4 раза. Избранное привязывается к разным дублям, а `create_initial_reading_history` находит запись через `.first()` по названию и заполняет только одну. Сами фикстуры согласованы: 28 записей `read` ↔ 28 событий |
| П8 | Удаление избранного | `reading_history.favorite_id` — `ON DELETE CASCADE`: удаление книги из избранного удаляет историю и делает документы недоступными (404). Принимается как ограничение |
| П9 | Средняя оценка | `AVG(review.rating)` по всем отзывам книги, при отсутствии — «оценок пока нет» |
| П10 | Права доступа | Только владелец события (`reading_history.user_id`); чужое или несуществующее — 404 |
| П11 | Код ответа для «не дочитано» | Событие существует, но `to_status != 'read'` → 409 |
| П12 | PDF и кириллица | WeasyPrint требует Pango и шрифт с кириллицей в образе |
| П13 | Фронтенд | Нет смены статуса и просмотра истории; кнопку PDF нужно привязать к событию истории, а не к книге |

## 4. Решения (утверждены)

| № | Решение | Статус |
|---|---|---|
| Р1 (П1) | Имена `invoice.html`, `generate_invoice_pdf`, `order_id`, путь эндпоинта — как в требовании. Заголовок документа — «Запись читательского дневника» | Утверждено |
| Р2 (П2) | **`order_id` = `reading_history.id`**. Документ выдаётся на событие истории | **Утверждено** |
| Р3 (П3) | Дата прочтения = `reading_history.changed_at` этого события. **Новая миграция не нужна**, поле `favorite.read_at` не добавляется | Утверждено |
| Р4 (П4, П5) | Подходят события с `to_status = 'read'` **независимо от текущего статуса книги**. Повторные прочтения — отдельные документы | **Утверждено** |
| Р5 (П6, П7) | Устранить коллизии в фикстурах и сиде (см. шаг 2): сид выполняется под advisory-lock PostgreSQL, история дозаполняется для каждой записи `read` без события; `POST /favorites/` с `is_read=true` пишет событие истории и увеличивает `read_count` | **Утверждено** |
| Р6 (П8) | Удаление из избранного удаляет историю и документы — известное ограничение, не меняем | Принято |
| Р7 (П9) | `AVG(review.rating)` по книге, 1 знак, с числом отзывов: «4.3 из 5 (отзывов: 3)»; иначе «оценок пока нет» | Утверждено |
| Р8 (П10) | Только владелец события; чужое/несуществующее → 404 «Reading record not found» | Утверждено |
| Р9 (П11) | Событие не о прочтении → 409 «Документ доступен только для дочитанных книг» | Утверждено |
| Р10 (П12) | WeasyPrint + Jinja2; в `Dockerfile` — `libpango-1.0-0 libpangoft2-1.0-0 fonts-dejavu-core`; шрифт `DejaVu Sans` | Утверждено |
| Р11 (П13) | Фронтенд: выпадающий список статуса (только разрешённые переходы) через `PATCH /favorites/{id}/status`; раскрываемый блок «История» через `GET /favorites/{id}/history`; у каждого события «прочитано» — кнопка «Скачать запись дневника (PDF)» | **Утверждено** |
| Р12 | Postman: папка `Reports`; README — описание эндпоинта | Принято |
| Р13 (П13) | **Оформление (уточнение пользователя после реализации):** смена статуса — собственное меню `StatusMenu` вместо нативного `<select>` (список вариантов `<select>` рисует ОС и не стилизуется CSS); кнопка «История» — с шевроном и подсветкой открытого состояния | **Утверждено** |

## 5. Целевая структура изменений

```
backend/
  core/
    init_db.py                        # advisory-lock вокруг сида
    initial_data.py                   # дозаполнение истории для всех read без события
  api/v1/endpoints/
    favorites.py                      # POST с is_read=true пишет историю и read_count
    reports.py                        # НОВЫЙ (из MRGosling_bak, адаптировать)
    __init__.py                       # подключить reports router
  services/
    document.py                       # НОВЫЙ (из MRGosling_bak, переписать выборку)
  templates/
    invoice.html                      # НОВЫЙ (из MRGosling_bak почти без изменений)
requirements.txt                      # jinja2, weasyprint
Dockerfile                            # Pango + DejaVu
tests/
  test_documents.py                   # НОВЫЙ (из MRGosling_bak, переписать фейковую сессию)
  test_favorites.py                   # POST с is_read=true → событие истории
  test_initial_data.py                # НОВЫЙ (необязательно): дозаполнение истории
frontend/src/
  types.ts                            # ReadingStatus, Favorite.status, ReadingHistoryEntry
  services/favorites.ts               # changeFavoriteStatus, getFavoriteHistory, downloadInvoice
  pages/Favorites.tsx                 # список статуса, блок истории, кнопки PDF
  components/StatusMenu.tsx           # НОВЫЙ: выпадающее меню статуса в стиле сайта
  utils/readingStatus.ts              # НОВЫЙ: подписи статусов, зеркало ALLOWED_TRANSITIONS
  styles/index.css                    # .status-menu*, .history-toggle*, .favorite-history*
  test/FavoritesStatus.test.tsx       # НОВЫЙ
postman/library_api.postman_collection.json
README.md
```

Из `MRGosling_bak` **не переносить**: миграцию `c9b055c781db_add_read_at_to_favorite.py`, поле `read_at` в модели/схеме, логику `apply_read_status` в `favorites.py`, `random_read_date_this_year` в сиде, тесты `read_at` в `test_favorites.py`.

Извлечь файл из резервной ветки: `git show MRGosling_bak:<путь> > <путь>`.

## 6. Детальные шаги

### Шаг 1. Пересоздать БД (чистая отправная точка)
Текущая БД содержит дубли книг из-за гонки сида. После исправления шага 2:
```bash
docker compose down
docker volume ls | grep postgres          # имя тома, например library_project_postgres16_data
docker volume rm <имя_тома>
docker compose up -d --build
```
Проверка после старта:
```sql
select title, count(*) from book group by title having count(*) > 1;      -- 0 строк
select count(*) from favorite f where f.status = 'read'
  and not exists (select 1 from reading_history h
                  where h.favorite_id = f.id and h.to_status = 'read');  -- 0
```

### Шаг 2. Устранить коллизии в сиде и API (Р5)

**2.1. Гонка воркеров** — `backend/core/init_db.py`:
```python
from sqlalchemy import text
from backend.core.db import engine

SEED_LOCK_ID = 873_201  # произвольная константа проекта

async def init_db() -> None:
    async with engine.connect() as conn:
        await conn.execute(text('SELECT pg_advisory_lock(:id)'), {'id': SEED_LOCK_ID})
        try:
            await create_initial_users()
            await create_initial_data()
        finally:
            await conn.execute(text('SELECT pg_advisory_unlock(:id)'), {'id': SEED_LOCK_ID})
```
Воркеры выполняют сид по очереди; каждый следующий видит уже созданные данные (сид идемпотентен).
Альтернатива (если не подойдёт): запускать сид один раз в `entrypoint.sh` отдельной командой до старта uvicorn.

**2.2. Дозаполнение истории** — `create_initial_reading_history` в `backend/core/initial_data.py`:
- Оставить список `history_data` (даты `days_ago` для демо).
- После него — проход по **всем** `Favorite` со `status = READ`, у которых нет события `to_status = READ`, и создание события `want → read`:
  - `changed_at`: из `history_data` по паре (username, title), если есть; иначе случайная дата текущего года (с 1 января до текущего момента);
  - `book.read_count += 1` (как в существующем коде).
- Искать записи по `favorite.id`, а не через `.first()` по названию, — тогда дубли (если появятся) тоже получат событие.

**2.3. `POST /favorites/` с `is_read=true`** — `backend/api/v1/endpoints/favorites.py`:
- После создания записи со `status = READ` в той же транзакции добавить `ReadingHistory(from_status=WANT, to_status=READ)` и `update(Book).values(read_count=Book.read_count + 1)`.
- Логику вынести в `backend/services/reading_status.py` (например, `record_initial_read(session, favorite)`), чтобы не дублировать код из `_save_status_change`.
- Тест в `tests/test_favorites.py`: `POST` с `is_read=true` → в сессию добавлено событие `want → read`; с `is_read=false` — события нет.

### Шаг 3. Зависимости и Docker
- `requirements.txt`: `jinja2==3.1.6`, `weasyprint==70.0` (как в `MRGosling_bak`).
- `Dockerfile`: `libpango-1.0-0 libpangoft2-1.0-0 fonts-dejavu-core` в `apt-get install`.
- Локально: `uv pip install --python .venv/bin/python -r requirements.txt`. На хосте нет Pango — тест реального PDF будет пропущен, полная проверка в контейнере.

### Шаг 4. Шаблон `backend/templates/invoice.html`
Перенести из `MRGosling_bak` без изменений полей:
`record_id`, `reader_name`, `book_title`, `author_name`, `read_at` (строка `ДД.ММ.ГГГГ`), `avg_rating`, `generated_at`.
Строку «Номер записи» оставить — теперь это номер события истории.

### Шаг 5. `backend/services/document.py` — `DocumentService`
Перенести из `MRGosling_bak`, заменить выборку:

```python
class DocumentService:
    def __init__(self, session: AsyncSession, user: User) -> None: ...

    async def get_finished_record(self, order_id: int) -> ReadingHistory:
        # select(ReadingHistory).where(ReadingHistory.id == order_id)
        # + загрузка пользователя, книги и автора (см. ниже)
        # нет записи или record.user_id != self.user.id -> NotFoundError('Reading record not found')
        # record.to_status != ReadingStatus.READ       -> ConflictError('Документ доступен только для дочитанных книг')
        # текущий favorite.status НЕ проверяется (Р4)

    async def generate_invoice_pdf(self, order_id: int) -> bytes: ...
```

- В `ReadingHistory` нет relationship. Варианты: добавить в модель `user`/`book` (`relationship(viewonly=True)`) **или** отдельный запрос `select(ReadingHistory, User, Book, Author).join(...)`. Предпочтительно join-запрос — модель из `master` не меняется.
- `read_at` в контексте = `format_date(record.changed_at)`; ветка «дата не указана» больше не нужна (`changed_at` NOT NULL), константу `NO_DATE_TEXT` удалить.
- Средняя оценка, `format_reader_name`, `render_pdf` через `asyncio.to_thread` — без изменений.

### Шаг 6. Эндпоинт `backend/api/v1/endpoints/reports.py`
Перенести из `MRGosling_bak`. Обновить описания OpenAPI:
- `order_id` — номер записи истории чтения (`reading_history.id`);
- 404 — запись не найдена или принадлежит другому пользователю; 409 — событие не о прочтении.
Подключить в `endpoints/__init__.py`: `prefix='/reports'`, `tags=['Reports']`.

### Шаг 7. Тесты backend `tests/test_documents.py`
Перенести из `MRGosling_bak`, переписать фейковые данные на `ReadingHistory` (+ `User`, `Book`, `Author`):
1. Контекст: среднее с округлением; «оценок пока нет»; имя читателя / `username`; дата из `changed_at`.
2. **Повторное прочтение**: два события `read` одной книги → два разных документа с разными датами.
3. **Книга сейчас в `reading`, событие `read` в прошлом** → 200 (Р4).
4. Событие `want → reading` → 409.
5. Чужое событие, несуществующее → 404; без токена → 401.
6. Эндпоинт: 200, `application/pdf`, `%PDF`, `filename="invoice_{order_id}.pdf"`, PDF для 3 разных книг.
7. Реальный WeasyPrint: `pytest.importorskip('weasyprint', exc_type=OSError)`.
Полный прогон: `pytest` (ожидается ≥ 318 + новые), в контейнере — `docker compose exec backend pytest tests/test_documents.py`.

### Шаг 8. Ручная проверка в Docker
```bash
B=http://localhost:8000/api/v1
T=$(curl -s -X POST $B/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"reader6@example.com","password":"reader_password"}' | jq -r .access_token)
curl -s $B/favorites/ -H "Authorization: Bearer $T"                 # id записей со status=read
curl -s $B/favorites/<fav_id>/history -H "Authorization: Bearer $T" # id события to_status=read
curl -s -o /tmp/invoice_<id>.pdf -w '%{http_code}\n' \
  $B/reports/documents/invoice/<history_id>/pdf -H "Authorization: Bearer $T"
```
Сценарии: 3+ разные книги; событие не о прочтении → 409; чужое → 404; повторное прочтение (`read → reading → read` через `PATCH /status`) → два разных документа; после `read → reading` старый документ доступен.
Проверить текст PDF (кириллица, поля): `pypdf` в контейнере backend.

### Шаг 9. Фронтенд
1. `types.ts`:
   ```ts
   export type ReadingStatus = 'want' | 'reading' | 'read' | 'abandoned';
   export interface Favorite { id; user_id; book_id; is_read: boolean; status: ReadingStatus; }
   export interface ReadingHistoryEntry {
     id: number; favorite_id: number; user_id: number; book_id: number;
     from_status: ReadingStatus; to_status: ReadingStatus; changed_at: string;
   }
   ```
   Обновить фикстуры в существующих тестах (`BookDetailAuth.test.tsx` и др.), где создаётся `Favorite`.
2. `services/favorites.ts`:
   - `changeFavoriteStatus(id, status)` → `PATCH /favorites/{id}/status`;
   - `getFavoriteHistory(id)` → `GET /favorites/{id}/history`;
   - `downloadInvoice(historyId)` → `GET /reports/documents/invoice/{historyId}/pdf`, `responseType: 'blob'`, разбор JSON-ошибки из Blob (код из `MRGosling_bak`).
3. Константы в коде фронтенда (зеркало `ALLOWED_TRANSITIONS` backend):
   - подписи: `want` — «Хочу прочитать», `reading` — «Читаю», `read` — «Прочитано», `abandoned` — «Брошено»;
   - разрешённые переходы — как в `backend/services/reading_status.py`.
4. `pages/Favorites.tsx`:
   - бейдж текущего статуса;
   - меню «Изменить статус» (`StatusMenu`, см. п. 4а) — только разрешённые переходы из текущего; после ответа обновить запись; если блок истории открыт — перезагрузить историю;
   - кнопка «История» (см. п. 4б) раскрывает список событий: дата, «из → в»; у событий `to_status = 'read'` — кнопка «Скачать запись дневника (PDF)» (передаёт `history.id`);
   - ошибки 409 (конфликт версий) и 422 (недопустимый переход) — показывать текст `detail` через `getErrorMessage`;
   - `pages/Profile.tsx` — можно оставить подсчёт по `is_read` (поле синхронизируется) или перейти на `status === 'read'`.
4а. **Меню статуса** `components/StatusMenu.tsx` (Р13). Нативный `<select>` не используется: его выпадающий список рисует браузер/ОС и CSS к нему не применяется.
   - Пропсы: `options: ReadingStatus[]`, `onSelect(status)`, `label` (по умолчанию «Изменить статус»).
   - Разметка и ARIA: кнопка `aria-haspopup="listbox"`, `aria-expanded`, `aria-controls`; список `role="listbox"` с `aria-label` и `aria-activedescendant`; пункты `role="option"`, `aria-selected`.
   - Клавиатура: ↓/↑ на кнопке открывают меню (на первом/последнем пункте); в списке ↓/↑ (по кругу), Home/End, Enter/Пробел — выбор; Escape — закрыть и вернуть фокус на кнопку; Tab — закрыть.
   - Закрытие по клику вне меню (`mousedown` на `document`); `onMouseDown` пунктов с `preventDefault`, чтобы не терять фокус до выбора.
   - Стили (`styles/index.css`, переменные темы из `:root`):
     - `.status-menu__button` — как поля фильтров/кнопки сайта: `--color-surface`, рамка `--color-border`, `border-radius: 8px`, `padding: 9px 14px`, `font-weight: 600`; hover — фон `--color-bg`; фокус и открытое состояние — рамка `--color-primary` + `box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.15)`;
     - `.status-menu__chevron` — шеврон из рамок цвета `--color-muted`, при открытии поворот вверх (`transition: transform 0.2s`);
     - `.status-menu__list` — карточка: `position: absolute`, под кнопкой с отступом 6px, выравнивание по правому краю, `border-radius: var(--radius)`, `box-shadow: var(--shadow)`, `z-index: 20`, анимация появления `status-menu-in` 0.12s;
     - `.status-menu__option` — `padding: 8px 12px`, скругление 8px; активный пункт (`--active`, наведение или клавиатура) — фон `--color-bg`, текст `--color-primary`;
     - `.status-menu__dot` — цветная точка статуса: `want` #f59e0b, `reading` `--color-primary`, `read` #16a34a, `abandoned` `--color-muted` (жёлтый/зелёный согласованы с бейджами).
4б. **Кнопка «История»** (Р13):
   - классы `btn btn--ghost history-toggle`, в открытом состоянии добавляется `history-toggle--open`; подпись всегда «История» (состояние показывают шеврон и цвет);
   - `aria-expanded` и `aria-controls="history-{favorite.id}"`, у блока истории — соответствующий `id`;
   - `.history-toggle__icon` — шеврон из рамок `currentColor`, вниз в закрытом состоянии и вверх в открытом (`transition: transform 0.2s`);
   - `.history-toggle--open` — рамка и текст `--color-primary`.
   - Карточка записи: `.favorite-row` — колонка (основная строка `.favorite-row__main` + блок истории), действия `.favorite-row__actions` с переносом; блок истории `.favorite-history` отделён верхней рамкой.
5. Тесты (Vitest + RTL) `test/FavoritesStatus.test.tsx`:
   - список статуса содержит только разрешённые переходы (для `read` — только «Читаю»);
   - смена статуса вызывает `changeFavoriteStatus(id, status)`;
   - раскрытие истории вызывает `getFavoriteHistory`, события отображаются;
   - кнопка PDF есть только у событий `read` и вызывает `downloadInvoice(history.id)`;
   - кнопка «История» переключает `aria-expanded` и класс `history-toggle--open`, повторный клик скрывает события;
   - меню статуса: открытие ↓, закрытие по Escape с возвратом фокуса, выбор стрелками + Enter; закрытие по клику вне меню без смены статуса.
6. Проверки (Node на хосте нет — в контейнере):
   ```bash
   docker run --rm -v "$PWD/frontend":/app -v libfe_nm:/app/node_modules -w /app node:20-alpine \
     sh -c "npm ci && npx vitest run && npm run lint && npx tsc -b"
   docker volume rm libfe_nm
   ```
   После — пересобрать gateway: `docker compose -f docker-compose.dev.yml up -d --build gateway`.

### Шаг 10. Документация и Postman
- `README.md`: раздел «Отчёты и документы» — `order_id` = номер события истории; «Избранное» — статусы и история.
- Postman, папка `Reports`: вход reader6 → `GET /favorites/` → `GET /favorites/{id}/history` (сохранить id события `read` и не-`read`, если есть) → PDF 200 → 409 → 404 → 401. Прогон: `docker run --rm --network host -v "$PWD/postman":/etc/newman postman/newman:alpine run library_api.postman_collection.json --folder Reports`.

## 7. Чек-лист

- [x] Решения утверждены пользователем (версия 2)
- [x] Шаг 1. БД пересоздана, дублей книг нет, у всех `read` есть событие в истории
- [x] Шаг 2. Advisory-lock сида; дозаполнение истории; `POST /favorites/` пишет историю + тесты
- [x] Шаг 3. Зависимости и Dockerfile
- [x] Шаг 4. Шаблон `invoice.html`
- [x] Шаг 5. `DocumentService` на `reading_history`
- [x] Шаг 6. Эндпоинт и регистрация роутера
- [x] Шаг 7. Тесты backend проходят (`pytest`), PDF-тест — в контейнере
- [x] Шаг 8. Ручная проверка PDF (3+ книги, повторное прочтение, 409/404)
- [x] Шаг 9. Фронтенд: статус, история, PDF + тесты, lint, tsc
- [x] Шаг 10. README и Postman

## 7a. Итоги реализации версии 2 (2026-12-29)

- **Сид**: advisory-lock в `init_db.py`; `create_initial_reading_history` дозаполняет событие для каждой записи `read` без него (по `favorite.id`, дата из `history_data` или случайная в текущем году). После пересоздания БД: 16 книг без дублей, 28 записей `read` ↔ 28 событий, 4 воркера стартуют без ошибок.
- **`POST /favorites/`** с `is_read=true` пишет событие `want → read` и увеличивает `read_count` (`record_initial_read` в `services/reading_status.py`; общий `increment_read_count`).
- **Документ**: `DocumentService(session, user).generate_invoice_pdf(order_id)`, `order_id` = `reading_history.id`; выборка одним join-запросом, модель `ReadingHistory` не менялась. Миграций не добавлено.
- **Тесты backend**: 341 passed, 1 skipped локально (реальный PDF без Pango); в контейнере `test_documents.py` — 22 passed.
- **Ручная проверка**: reader6, книга «Сто лет одиночества» — события 13 (read) и 30 (повторный read) → два документа с разными датами; 29/31 (read → reading) → 409; документ 13 доступен после возврата в «читаю»; чужое → 404, без токена → 401. «Оценок пока нет» проверено на «Старик и море» через `POST` с `is_read=true` (тестовая запись удалена).
- **Фронтенд**: `utils/readingStatus.ts` (подписи и зеркало `ALLOWED_TRANSITIONS`), меню статуса, раскрываемая история, PDF у событий `read`. Старый `FavoritesInvoice.test.tsx` не переносился. Lint и `tsc -b` без ошибок. Gateway пересобран.
- **Оформление (Р13, доработка после ревью интерфейса)**: нативный `<select>` заменён компонентом `components/StatusMenu.tsx` со стилизованными кнопкой и списком (цветные точки статусов, ARIA listbox, управление с клавиатуры, закрытие по клику вне); кнопка «История» получила шеврон и подсветку открытого состояния. Прежние стили `.status-select` удалены. `FavoritesStatus.test.tsx` — 8 тестов; Vitest всего — 47 passed.
- **Postman**: папка `Reports`, 11 запросов, 19 проверок (включая read → reading → read), newman — без ошибок; коллекция возвращает книгу в `read`, повторный прогон безопасен.
- В демо-БД после ручной проверки у записи reader6 / «Сто лет одиночества» (`favorite.id = 21`) есть дополнительные события истории.

## 8. Справка по окружению

- Ветки: рабочая — `MrGosling` (коммит `4decfed`, расходится с `origin/MrGosling`; не делать `push --force` без решения пользователя); резерв первой реализации — `MRGosling_bak` (`64e08e4`).
- Миграции: `f8ffc6e2596e` → `a3c9d1e7b2f4` (head). Новых миграций по этому плану нет.
- Локальное окружение: `.venv` (Python 3.11, `uv`). Активация: `source .venv/bin/activate`.
- Alembic локально (хост `db` недоступен вне Docker):
  ```bash
  set -a && source .env && set +a
  export DATABASE_URL="postgresql+asyncpg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@localhost:${POSTGRES_PORT}/${POSTGRES_DB}"
  alembic current && alembic check
  ```
- Тестовые учётные записи: `reader1..6@example.com` / `reader_password`, `user@example.com` / `user_password`.
