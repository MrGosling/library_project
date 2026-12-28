import contextlib
from datetime import datetime, timedelta, timezone
from typing import AsyncGenerator

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import settings
from backend.core.db import AsyncSessionLocal
from backend.core.security import hash_password
from backend.models.user import User, UserRole


@contextlib.asynccontextmanager
async def get_async_session_context() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session


async def create_user(
    username: str,
    email: str,
    password: str,
    role: UserRole = UserRole.READER,
    is_superuser: bool = False,
    registered_days_ago: int = 0,
) -> None:
    async with get_async_session_context() as session:
        result = await session.execute(select(User).where(User.email == email))
        user = result.scalars().first()
        if user is None:
            new_user = User(
                username=username,
                email=email,
                password=hash_password(password),
                role=role,
                is_superuser=is_superuser,
                created_at=datetime.now(timezone.utc)
                - timedelta(days=registered_days_ago),
            )
            session.add(new_user)
            await session.commit()


async def create_first_superuser() -> None:
    email = settings.first_superuser_email
    password = settings.first_superuser_password
    if email and password:
        await create_user(
            username=UserRole.ADMIN,
            email=email,
            password=password,
            role=UserRole.ADMIN,
            is_superuser=True,
        )


async def create_initial_users() -> None:
    print('Creating initial superuser...')
    await create_first_superuser()
    print('Creating initial user...')
    await create_user(
        username='user',
        email='user@example.com',
        password='user_password',
        role=UserRole.READER,
        registered_days_ago=90,
    )
    print('Creating initial readers...')
    readers_days_ago = (75, 70, 28, 60, 20, 5)
    for number, days_ago in enumerate(readers_days_ago, start=1):
        await create_user(
            username=f'reader{number}',
            email=f'reader{number}@example.com',
            password='reader_password',
            role=UserRole.READER,
            registered_days_ago=days_ago,
        )
