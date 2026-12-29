from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.db import get_async_session
from backend.core.dependencies import get_current_user
from backend.models.user import User
from backend.services.document import DocumentService

router = APIRouter()


@router.get(
    '/documents/invoice/{order_id}/pdf',
    summary='Запись читательского дневника (PDF)',
    response_class=Response,
    responses={
        200: {
            'content': {'application/pdf': {}},
            'description': 'PDF-документ',
        },
        401: {'description': 'Требуется авторизация'},
        404: {
            'description': (
                'Запись истории не найдена или принадлежит другому'
            )
        },
        409: {'description': 'Запись истории не о прочтении книги'},
    },
    description=(
        '`order_id` — номер записи истории чтения (`reading_history.id`). '
        'Подходят только события перехода в статус «read»; документ '
        'доступен и после смены статуса книги.'
    ),
)
async def get_invoice_pdf(
    order_id: int,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
) -> Response:
    pdf = await DocumentService(session, current_user).generate_invoice_pdf(
        order_id
    )
    return Response(
        content=pdf,
        media_type='application/pdf',
        headers={
            'Content-Disposition': (
                f'attachment; filename="invoice_{order_id}.pdf"'
            )
        },
    )
