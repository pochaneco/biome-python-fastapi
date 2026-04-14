from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/biome"

    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:8080/api/v1/auth/google/callback"

    JWT_SECRET: str = "change-me-in-production"
    SESSION_TOKEN_TTL: int = 3600
    REFRESH_TOKEN_TTL: int = 2592000

    API_KEY_DEFAULT_EXPIRY: int = 365
    RATE_LIMIT_PER_MINUTE: int = 100

    CORS_ALLOWED_ORIGINS: list[str] = ["http://localhost:3000"]
    FRONTEND_URL: str = "http://localhost:3000"


@lru_cache
def get_settings() -> Settings:
    return Settings()
