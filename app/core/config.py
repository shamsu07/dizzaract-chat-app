from typing import ClassVar

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    local_dev_jwt_secret: ClassVar[str] = "dev-only-do-not-use-in-production-secret"
    app_name: str = "Realtime AI Chat Backend"
    environment: str = "local"
    instance_id: str = "local"
    database_url: str = "postgresql+asyncpg://app:app@localhost:5432/app"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret_key: str = local_dev_jwt_secret
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 7
    cors_origins: str = ""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    @model_validator(mode="after")
    def reject_dev_jwt_secret_outside_local(self) -> "Settings":
        if self.environment != "local" and self.jwt_secret_key == self.local_dev_jwt_secret:
            raise ValueError("JWT_SECRET_KEY must be set outside local env")
        return self


settings = Settings()
