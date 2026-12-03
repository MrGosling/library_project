from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

SortOrder = Literal['asc', 'desc']


async def paginate(
    session: AsyncSession,
    statement,
    *,
    model,
    page: int,
    per_page: int,
    sort_column,
    sort_order: SortOrder,
) -> dict:
    """Посчитать отфильтрованные записи и выбрать нужную страницу."""
    count_statement = select(func.count()).select_from(statement.subquery())
    total = (await session.execute(count_statement)).scalar_one()
    order = sort_column.asc() if sort_order == 'asc' else sort_column.desc()
    # ID гарантирует стабильный порядок при совпадении значений sort_by.
    statement = (
        statement.order_by(order, model.id.asc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    result = await session.execute(statement)
    return {
        'items': list(result.scalars().all()),
        'total': total,
        'page': page,
        'per_page': per_page,
        'total_pages': (total + per_page - 1) // per_page,
    }
