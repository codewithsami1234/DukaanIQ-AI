import pytest

from app.core.config import Settings, assert_production_config, normalize_database_url


def _settings(**overrides: str) -> Settings:
    values = {
        "app_env": "production",
        "jwt_secret": "x" * 48,
        "database_url": "postgresql://USER:PASSWORD@ep-example.neon.tech/neondb",
        "cors_origins": "https://dukaaniq.vercel.app",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_sqlite_url_is_unchanged_for_local_development():
    assert normalize_database_url("sqlite:///./dukaaniq.db", False) == "sqlite:///./dukaaniq.db"
    assert normalize_database_url("sqlite://", False) == "sqlite://"


def test_neon_url_uses_psycopg_and_requires_ssl_in_production():
    url = normalize_database_url("postgresql://USER:PASSWORD@ep-example.neon.tech/neondb", True)
    assert url.startswith("postgresql+psycopg://USER:PASSWORD@ep-example.neon.tech/neondb")
    assert url.endswith("sslmode=require")


def test_postgres_alias_keeps_an_existing_ssl_mode():
    url = normalize_database_url("postgres://USER:PASSWORD@host/db?sslmode=require", False)
    assert url == "postgresql+psycopg://USER:PASSWORD@host/db?sslmode=require"


def test_production_rejects_a_missing_or_placeholder_secret():
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        assert_production_config(_settings(jwt_secret=""))
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        assert_production_config(_settings(jwt_secret="replace-with-a-long-random-string"))


def test_production_rejects_wildcard_or_local_cors_and_sqlite():
    with pytest.raises(RuntimeError, match="CORS_ORIGINS"):
        assert_production_config(_settings(cors_origins="*"))
    with pytest.raises(RuntimeError, match="CORS_ORIGINS"):
        assert_production_config(_settings(cors_origins="http://localhost:5173"))
    with pytest.raises(RuntimeError, match="PostgreSQL"):
        assert_production_config(_settings(database_url="sqlite:///./dukaaniq.db"))


def test_local_development_keeps_sqlite_without_a_secret():
    assert_production_config(
        _settings(app_env="development", jwt_secret="", database_url="sqlite:///./dukaaniq.db", cors_origins="http://localhost:5173")
    )
