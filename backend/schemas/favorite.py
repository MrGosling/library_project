from pydantic import BaseModel, ConfigDict


class FavoriteBase(BaseModel):
    book_id: int
    is_read: bool = False


class FavoriteCreate(FavoriteBase):
    model_config = ConfigDict(extra='forbid')


class FavoriteUpdate(BaseModel):
    is_read: bool


class FavoriteRead(FavoriteBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
