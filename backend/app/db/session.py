import os
from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool, StaticPool

from app.core.config import get_settings, normalize_database_url


def engine_options(database_url: str, settings, *, serverless: bool = False) -> dict:
    """Build SQLAlchemy engine options.

    A long-running process keeps a small pool. A serverless host must not hold
    a pool open across requests, or several instances exhaust Neon connections.
    """
    engine_kwargs: dict = {}
    if database_url.startswith("sqlite"):
        engine_kwargs["connect_args"] = {"check_same_thread": False}
        if database_url in {"sqlite://", "sqlite:///:memory:"}:
            engine_kwargs["poolclass"] = StaticPool
    elif database_url.startswith("postgresql"):
        engine_kwargs["pool_pre_ping"] = True
        if serverless:
            engine_kwargs["poolclass"] = NullPool
        else:
            engine_kwargs["pool_size"] = settings.db_pool_size
            engine_kwargs["max_overflow"] = settings.db_max_overflow
            engine_kwargs["pool_recycle"] = settings.db_pool_recycle_seconds
            engine_kwargs["pool_timeout"] = 30
    return engine_kwargs


settings = get_settings()
database_url = normalize_database_url(settings.database_url, settings.app_env.strip().lower() == "production")
engine = create_engine(
    database_url,
    **engine_options(database_url, settings, serverless=os.environ.get("VERCEL") == "1"),
)

_SQLITE_LOCKING = set()


def install_sqlite_locking(target) -> None:
    """Take SQLite's write lock at BEGIN so two stock checks cannot both pass."""
    if id(target) in _SQLITE_LOCKING:
        return
    _SQLITE_LOCKING.add(id(target))

    @event.listens_for(target, "connect")
    def _sqlite_connect(dbapi_connection, _connection_record) -> None:
        if target.dialect.name != "sqlite":
            return
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()
        dbapi_connection.isolation_level = None

    @event.listens_for(target, "begin")
    def _sqlite_begin(connection) -> None:
        if connection.dialect.name == "sqlite":
            connection.exec_driver_sql("BEGIN IMMEDIATE")


install_sqlite_locking(engine)


SessionLocal = sessionmaker(bind=engine, autoflush=True, autocommit=False, expire_on_commit=False)


def ensure_sqlite_parent(url: str) -> None:
    if not url.startswith("sqlite"):
        return
    if url in {"sqlite://", "sqlite:///:memory:"} or ":memory:" in url:
        return
    path = url.removeprefix("sqlite:///")
    parent = Path(path).expanduser().parent
    if str(parent) not in {"", "."}:
        parent.mkdir(parents=True, exist_ok=True)


def prepare_runtime(bind=None) -> None:
    """Check that the database answers. Does not create tables or change rows."""
    target = bind or engine
    with target.connect() as connection:
        connection.execute(text("SELECT 1"))
        connection.rollback()


def shutdown_runtime() -> None:
    """Release pooled Postgres connections. The shared in-memory test database stays open."""
    if database_url in {"sqlite://", "sqlite:///:memory:"}:
        return
    engine.dispose()


def get_db():
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
