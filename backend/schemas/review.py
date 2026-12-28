from pydantic import BaseModel, ConfigDict, Field


class ReviewBase(BaseModel):
    rating: int = Field(..., ge=1, le=5, description='Оценка от 1 до 5')
    text: str | None = None
    book_id: int


class ReviewCreate(ReviewBase):
    model_config = ConfigDict(extra='forbid')


class ReviewRead(ReviewBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
