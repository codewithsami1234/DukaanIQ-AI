from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings, normalize_database_url
from app.db.base import Base

settings = get_settings()
database_url = normalize_database_url(settings.database_url, settings.app_env.strip().lower() == "production")
engine_kwargs: dict = {}
if database_url.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False}
    if database_url in {"sqlite://", "sqlite:///:memory:"}:
        engine_kwargs["poolclass"] = StaticPool
elif database_url.startswith("postgresql"):
    engine_kwargs["pool_pre_ping"] = True
    engine_kwargs["pool_size"] = 5
    engine_kwargs["max_overflow"] = 5

engine = create_engine(database_url, **engine_kwargs)


@event.listens_for(engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    if database_url.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=True, autocommit=False, expire_on_commit=False)


def _ensure_sqlite_parent(url: str) -> None:
    if not url.startswith("sqlite"):
        return
    if url in {"sqlite://", "sqlite:///:memory:"} or ":memory:" in url:
        return
    path = url.removeprefix("sqlite:///")
    parent = Path(path).expanduser().parent
    if str(parent) not in {"", "."}:
        parent.mkdir(parents=True, exist_ok=True)


def init_db() -> None:
    """Create missing tables. Does not drop tables, seed accounts, or update existing rows."""
    from app.models import entities  # noqa: F401

    _ensure_sqlite_parent(database_url)
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
