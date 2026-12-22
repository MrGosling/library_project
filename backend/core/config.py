from functools import lru_cache
from typing import Literal

from pydantic import Field

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    postgres_user: str = 'POSTGRES_USER'
    postgres_password: str = 'POSTGRES_PASSWORD'
    postgres_db: str = 'POSTGRES_DB'
    postgres_host: str = 'POSTGRES_HOST'
    postgres_port: int = 'POSTGRES_PORT'

    @property
    def database_url(self) -> str:
        return f'postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}'

    secret_key: str | None = Field(default=None, repr=False)
    algorithm: Literal['HS256'] = 'HS256'
    access_token_expire_minutes: int = Field(default=30, gt=0)

    title: str = 'Library API'
    first_superuser_email: str | None = 'FIRST_SUPERUSER_EMAIL'
    first_superuser_password: str | None = 'FIRST_SUPERUSER_PASSWORD'
    google_books_api_url: str | None = 'GOOGLE_BOOKS_API_URL'
    google_books_api_key: str | None = 'GOOGLE_BOOKS_API_KEY'

    ollama_base_url: str = 'OLLAMA_BASE_URL'
    ollama_model: str = 'OLLAMA_MODEL'
    ollama_timeout: int = 'OLLAMA_TIMEOUT'

    cors_origins_str: str = 'CORS_ORIGINS_STR'

    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins_str.split(',')
            if origin.strip()
        ]

    model_config: SettingsConfigDict = {
        'env_file': '.env',
        'env_file_encoding': 'utf-8',
        'extra': 'ignore',
    }


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings: Settings = get_settings()
