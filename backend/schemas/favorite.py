from datetime import datetime

from pydantic import BaseModel, ConfigDict

from backend.models.favorite import ReadingStatus


class FavoriteBase(BaseModel):
    book_id: int
    is_read: bool = False


class FavoriteCreate(FavoriteBase):
    model_config = ConfigDict(extra='forbid')


class FavoriteUpdate(BaseModel):
    is_read: bool


class FavoriteStatusUpdate(BaseModel):
    model_config = ConfigDict(extra='forbid')

    status: ReadingStatus


class FavoriteRead(FavoriteBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    status: ReadingStatus


class ReadingHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    favorite_id: int
    user_id: int
    book_id: int
    from_status: ReadingStatus
    to_status: ReadingStatus
    changed_at: datetime
