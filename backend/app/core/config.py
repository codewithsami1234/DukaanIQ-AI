from functools import lru_cache
import secrets

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "DukaanIQ AI"
    app_env: str = "development"
    database_url: str = "sqlite:///./dukaaniq.db"
    jwt_secret: str = ""
    access_token_expire_minutes: int = 60 * 24 * 7
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    ai_provider: str = "local"
    ai_provider_url: str = ""
    ai_provider_api_key: str = ""
    app_timezone: str = "Asia/Karachi"

    def cors_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


_PLACEHOLDER_SECRETS = {
    "replace-with-a-long-random-string",
    "change-me",
    "secret",
}


def normalize_database_url(url: str, production: bool) -> str:
    """Accept a Neon URL as pasted. SQLite URLs are left unchanged."""
    value = url.strip()
    if value.startswith("postgres://"):
        value = "postgresql+psycopg://" + value[len("postgres://") :]
    elif value.startswith("postgresql+psycopg2://"):
        value = "postgresql+psycopg://" + value[len("postgresql+psycopg2://") :]
    elif value.startswith("postgresql://"):
        value = "postgresql+psycopg://" + value[len("postgresql://") :]
    if production and value.startswith("postgresql") and "sslmode=" not in value:
        joiner = "&" if "?" in value else "?"
        value = f"{value}{joiner}sslmode=require"
    return value


def assert_production_config(settings: Settings) -> None:
    """Refuse to serve production traffic with a local database or a weak secret."""
    if settings.app_env.strip().lower() != "production":
        return
    secret = settings.jwt_secret.strip()
    if len(secret) < 32 or secret.lower() in _PLACEHOLDER_SECRETS:
        raise RuntimeError("JWT_SECRET must be a unique random string of at least 32 characters in production.")
    origins = settings.cors_list()
    if not origins or any(origin == "*" or not origin.startswith("https://") for origin in origins):
        raise RuntimeError("CORS_ORIGINS must list the https Vercel origin in production. Do not use * or localhost.")
    if not normalize_database_url(settings.database_url, True).startswith("postgresql+psycopg://"):
        raise RuntimeError("Production DATABASE_URL must be a PostgreSQL URL.")


def jwt_secret() -> str:
    settings = get_settings()
    if settings.jwt_secret.strip():
        return settings.jwt_secret.strip()
    # Ephemeral secret: sessions do not survive a process restart until JWT_SECRET is set.
    global _EPHEMERAL_SECRET
    if not _EPHEMERAL_SECRET:
        _EPHEMERAL_SECRET = secrets.token_urlsafe(48)
    return _EPHEMERAL_SECRET


_EPHEMERAL_SECRET = ""
