import pytest

from app.core.config import Settings, assert_production_config, normalize_database_url


def _settings(**overrides: object) -> Settings:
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


def test_production_accepts_locked_down_defaults():
    assert_production_config(_settings())
    assert_production_config(_settings(rate_limit_trust_proxy=False))
    assert_production_config(_settings(rate_limit_trust_proxy=True))
    assert_production_config(_settings(cors_origins="https://dukaandiq-web.vercel.app"))


def test_production_rejects_debug_insecure_limits_and_disabled_ssl():
    with pytest.raises(RuntimeError, match="DEBUG"):
        assert_production_config(_settings(debug=True))
    with pytest.raises(RuntimeError, match="ACCESS_TOKEN_EXPIRE_MINUTES"):
        assert_production_config(_settings(access_token_expire_minutes=0))
    with pytest.raises(RuntimeError, match="LOGIN_RATE_LIMIT"):
        assert_production_config(_settings(login_rate_limit=0))
    with pytest.raises(RuntimeError, match="SSL"):
        assert_production_config(_settings(database_url="postgresql://user:password@db.internal/shop?sslmode=disable"))


def test_cors_uses_only_the_configured_origins():
    from app.core.config import get_settings
    from app.main import app

    configured = get_settings().cors_list()
    found = None
    for layer in app.user_middleware:
        if getattr(layer, "cls", None) is not None and layer.cls.__name__ == "CORSMiddleware":
            found = layer.kwargs.get("allow_origins")
    assert found == configured
    assert "*" not in found


def test_ready_checks_the_database(client):
    response = client.get("/api/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "ok"}


def test_unhandled_error_hides_secrets(monkeypatch, caplog):
    import logging

    from fastapi.testclient import TestClient

    from app.main import app

    secret = "postgresql://user:secret-password@db.internal/shop token=super-secret-token"

    def boom(_statement: str) -> None:
        raise RuntimeError(secret)

    monkeypatch.setattr("app.api.routes.health.text", boom)
    caplog.set_level(logging.ERROR)
    with TestClient(app, raise_server_exceptions=False) as raw:
        response = raw.get("/api/health")
    assert response.status_code == 500
    assert response.json()["detail"] == "Something went wrong. Please try again."
    body = response.text
    assert "secret-password" not in body
    assert "super-secret-token" not in body
    assert "Traceback" not in body
    assert "secret-password" not in caplog.text
    assert "super-secret-token" not in caplog.text


def test_local_development_keeps_sqlite_without_a_secret():
    assert_production_config(
        _settings(app_env="development", jwt_secret="", database_url="sqlite:///./dukaaniq.db", cors_origins="http://localhost:5173")
    )


def test_serverless_postgres_does_not_keep_a_connection_pool():
    from sqlalchemy.pool import NullPool

    from app.db.session import engine_options

    options = engine_options(
        "postgresql+psycopg://USER:PASSWORD@ep-example.neon.tech/neondb?sslmode=require",
        _settings(),
        serverless=True,
    )
    assert options["poolclass"] is NullPool
    assert "pool_size" not in options


def test_long_running_postgres_keeps_a_small_pool():
    options = __import__("app.db.session", fromlist=["engine_options"]).engine_options(
        "postgresql+psycopg://USER:PASSWORD@ep-example.neon.tech/neondb?sslmode=require",
        _settings(db_pool_size=2, db_max_overflow=1, db_pool_recycle_seconds=300),
        serverless=False,
    )
    assert options["pool_size"] == 2
    assert options["max_overflow"] == 1
    assert "poolclass" not in options
