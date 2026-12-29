from datetime import date

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.db import get_async_session
from backend.core.dependencies import get_current_user, require_role
from backend.models.user import User, UserRole
from backend.schemas.reports import (
    CategorySales,
    KPISummary,
    ReportPeriod,
    SalesChartData,
    TopProduct,
)
from backend.services.analytics import AnalyticsService
from backend.services.dashboard import DashboardService
from backend.services.document import DocumentService
from backend.services.report_exports import generate_csv, generate_excel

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


@router.get(
    '/dashboard/kpi',
    response_model=KPISummary,
    summary='KPI библиотеки',
    dependencies=[Depends(require_role(UserRole.ADMIN))],
)
async def get_kpi_summary(
    period: ReportPeriod = 'month',
    session: AsyncSession = Depends(get_async_session),
) -> KPISummary:
    return await DashboardService(session).get_kpi_summary(period)


@router.get(
    '/dashboard/sales-chart',
    response_model=list[SalesChartData],
    summary='Динамика прочтений по дням',
    dependencies=[Depends(require_role(UserRole.ADMIN))],
)
async def get_sales_chart(
    period: ReportPeriod = 'week',
    session: AsyncSession = Depends(get_async_session),
) -> list[SalesChartData]:
    return await DashboardService(session).get_sales_chart_data(period)


@router.get(
    '/dashboard/top-products',
    response_model=list[TopProduct],
    summary='Топ дочитанных книг',
    dependencies=[Depends(require_role(UserRole.ADMIN))],
)
async def get_top_products(
    limit: int = Query(default=10, ge=1),
    session: AsyncSession = Depends(get_async_session),
) -> list[TopProduct]:
    return await DashboardService(session).get_top_products(limit)


@router.get(
    '/analytics/sales-by-category',
    response_model=list[CategorySales],
    summary='Прочтения по категориям',
    dependencies=[Depends(require_role(UserRole.ADMIN))],
)
async def sales_by_category(
    date_from: date,
    date_to: date,
    session: AsyncSession = Depends(get_async_session),
) -> list[CategorySales]:
    return await AnalyticsService(session).sales_by_category(date_from, date_to)


@router.get(
    '/analytics/sales-by-category/csv',
    response_class=StreamingResponse,
    summary='Экспорт отчёта в CSV',
    dependencies=[Depends(require_role(UserRole.ADMIN))],
    responses={200: {'content': {'text/csv': {}}}},
)
async def export_sales_csv(
    date_from: date,
    date_to: date,
    session: AsyncSession = Depends(get_async_session),
) -> StreamingResponse:
    data = await AnalyticsService(session).sales_by_category(date_from, date_to)
    return StreamingResponse(
        iter([generate_csv(data)]),
        media_type='text/csv',
        headers={'Content-Disposition': 'attachment; filename=sales_by_category.csv'},
    )


@router.get(
    '/analytics/sales-by-category/excel',
    response_class=StreamingResponse,
    summary='Экспорт отчёта в Excel',
    dependencies=[Depends(require_role(UserRole.ADMIN))],
    responses={
        200: {
            'content': {
                'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': {}
            }
        }
    },
)
async def export_sales_excel(
    date_from: date,
    date_to: date,
    session: AsyncSession = Depends(get_async_session),
) -> StreamingResponse:
    data = await AnalyticsService(session).sales_by_category(date_from, date_to)
    return StreamingResponse(
        iter([generate_excel(data)]),
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition': 'attachment; filename=sales_by_category.xlsx'},
    )
