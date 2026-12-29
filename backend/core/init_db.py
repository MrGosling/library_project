from sqlalchemy import text

from backend.core.db import engine
from backend.core.initial_data import create_initial_data
from backend.core.user import create_initial_users

# Ключ advisory-lock PostgreSQL для начального наполнения БД.
# Несколько воркеров uvicorn стартуют одновременно; без блокировки каждый
# создаёт свои копии данных (дубли книг). С блокировкой сид идёт по очереди,
# а каждый следующий воркер видит уже созданные данные.
SEED_LOCK_ID = 873_201


async def init_db() -> None:
    async with engine.connect() as conn:
        await conn.execute(
            text('SELECT pg_advisory_lock(:id)'), {'id': SEED_LOCK_ID}
        )
        try:
            await create_initial_users()
            await create_initial_data()
        finally:
            await conn.execute(
                text('SELECT pg_advisory_unlock(:id)'), {'id': SEED_LOCK_ID}
            )
