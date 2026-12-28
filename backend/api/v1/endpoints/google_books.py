from typing import Any

from fastapi import APIRouter, Depends, Query

from backend.integrations.google_books.service import google_books_service
from backend.core.dependencies import get_current_user

router = APIRouter()


@router.get(
    path='/',
    summary='Поиск книг в Google Books',
    description='Позволяет искать книги через Google Books API по заданной строке запроса.',
    dependencies=[Depends(get_current_user)],
)
async def search_google_books(
    query: str = Query(..., description='Строка запроса для поиска книг'),
) -> dict[str, Any]:
    """
    Поиск книг с использованием Google Books API.
    """
    result = await google_books_service.search_books(query)
    return result
