"""Settings, read once from environment variables or backend/.env."""

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "EduTherapy API"
    environment: str = "development"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5433/edutherapy"
    # Shared with the Next.js app: tokens it signs are accepted here.
    auth_secret: str = ""
    session_cookie: str = "et_session"
    allowed_origins: str = "http://localhost:3000"

    @field_validator("database_url")
    @classmethod
    def _use_psycopg3(cls, v: str) -> str:
        # Accept the plain "postgresql://" URL the Next.js app uses and pick the psycopg 3 driver.
        if v.startswith("postgresql://"):
            return "postgresql+psycopg://" + v.removeprefix("postgresql://")
        if v.startswith("postgres://"):
            return "postgresql+psycopg://" + v.removeprefix("postgres://")
        return v

    @property
    def origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    def check(self) -> None:
        if len(self.auth_secret) < 32:
            raise RuntimeError(
                "AUTH_SECRET is missing or shorter than 32 characters. "
                "Copy the AUTH_SECRET value from the Next.js app's .env into backend/.env."
            )


@lru_cache
def get_settings() -> Settings:
    return Settings()
