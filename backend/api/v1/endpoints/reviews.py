from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.db import get_async_session
from backend.core.exceptions import NotFoundError
from backend.core.dependencies import get_current_user
from backend.models.review import Review
from backend.models.user import User, UserRole
from backend.schemas.review import ReviewCreate, ReviewRead

router = APIRouter()


async def get_review_or_404(review_id: int, session: AsyncSession) -> Review:
    review = await session.get(Review, review_id)
    if review is None:
        raise NotFoundError('Review not found')
    return review


@router.get('/', response_model=list[ReviewRead], summary='Список отзывов')
async def get_reviews(session: AsyncSession = Depends(get_async_session)) -> list[ReviewRead]:
    result = await session.execute(select(Review))
    return result.scalars().all()


@router.get('/{review_id}', response_model=ReviewRead, summary='Получить отзыв')
async def get_review(review_id: int, session: AsyncSession = Depends(get_async_session)) -> ReviewRead:
    return await get_review_or_404(review_id, session)


@router.post('/', response_model=ReviewRead, status_code=status.HTTP_201_CREATED, summary='Создать отзыв')
async def create_review(data: ReviewCreate, current_user: User = Depends(get_current_user), session: AsyncSession = Depends(get_async_session)) -> ReviewRead:
    review = Review(**data.model_dump(), user_id=current_user.id)
    session.add(review)
    await session.commit()
    await session.refresh(review)
    return review


@router.delete('/{review_id}', status_code=status.HTTP_204_NO_CONTENT, summary='Удалить отзыв')
async def delete_review(review_id: int, current_user: User = Depends(get_current_user), session: AsyncSession = Depends(get_async_session)) -> None:
    review = await get_review_or_404(review_id, session)
    if (
        review.user_id != current_user.id
        and current_user.role != UserRole.ADMIN
    ):
        raise HTTPException(
            status_code=403, detail='Cannot delete another user review'
        )
    await session.delete(review)
    await session.commit()
