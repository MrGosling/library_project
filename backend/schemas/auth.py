from pydantic import BaseModel, EmailStr

from backend.schemas.user import TokenResponse, UserRead


class AuthLogin(BaseModel):
    email: EmailStr
    password: str


class AuthLoginResponse(TokenResponse):
    user: UserRead
