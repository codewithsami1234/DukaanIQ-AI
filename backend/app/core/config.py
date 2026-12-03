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
    login_rate_limit: int = 8
    login_rate_window_seconds: int = 900
    register_rate_limit: int = 10
    register_rate_window_seconds: int = 3600
    parse_rate_limit: int = 30
    parse_rate_window_seconds: int = 60
    # Safe defaults for one server process: 8 failed logins per 15 minutes,
    # 10 registrations per hour, and 30 parses per minute.
    # Set RATE_LIMIT_TRUST_PROXY=true only when exactly one reverse proxy appends
    # the client address. Leave it false when clients connect directly; a
    # caller-supplied X-Forwarded-For header is then ignored.
    rate_limit_trust_proxy: bool = False
    debug: bool = False
    pdf_unicode_font: str = ""
    local_storage_dir: str = ""
    # Pool size for a long-running process. Vercel sets VERCEL=1 and uses no pool.
    db_pool_size: int = 5
    db_max_overflow: int = 5
    db_pool_recycle_seconds: int = 300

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
    normalized = normalize_database_url(settings.database_url, True)
    if not normalized.startswith("postgresql+psycopg://"):
        raise RuntimeError("Production DATABASE_URL must be a PostgreSQL URL.")
    if not any(mode in normalized for mode in ("sslmode=require", "sslmode=verify-full", "sslmode=verify-ca")):
        raise RuntimeError("Production DATABASE_URL must require SSL.")
    if settings.debug:
        raise RuntimeError("DEBUG must be disabled in production.")
    minutes = settings.access_token_expire_minutes
    if not isinstance(minutes, int) or isinstance(minutes, bool) or minutes < 15 or minutes > 60 * 24 * 30:
        raise RuntimeError("ACCESS_TOKEN_EXPIRE_MINUTES must be between 15 minutes and 30 days in production.")
    _assert_bounded("LOGIN_RATE_LIMIT", settings.login_rate_limit, 1, 50)
    _assert_bounded("LOGIN_RATE_WINDOW_SECONDS", settings.login_rate_window_seconds, 60, 3600)
    _assert_bounded("REGISTER_RATE_LIMIT", settings.register_rate_limit, 1, 50)
    _assert_bounded("REGISTER_RATE_WINDOW_SECONDS", settings.register_rate_window_seconds, 60, 86400)
    _assert_bounded("PARSE_RATE_LIMIT", settings.parse_rate_limit, 1, 120)
    _assert_bounded("PARSE_RATE_WINDOW_SECONDS", settings.parse_rate_window_seconds, 30, 3600)
    _assert_bounded("DB_POOL_SIZE", settings.db_pool_size, 1, 10)
    _assert_bounded("DB_MAX_OVERFLOW", settings.db_max_overflow, 0, 10)
    _assert_bounded("DB_POOL_RECYCLE_SECONDS", settings.db_pool_recycle_seconds, 30, 3600)
    if not isinstance(settings.rate_limit_trust_proxy, bool):
        raise RuntimeError("RATE_LIMIT_TRUST_PROXY must be true or false.")


def _assert_bounded(name: str, value: int, low: int, high: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < low or value > high:
        raise RuntimeError(f"{name} must be between {low} and {high} in production.")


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
