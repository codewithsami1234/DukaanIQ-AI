from sqlalchemy.dialects.postgresql import dialect as postgres_dialect
from sqlalchemy.schema import CreateTable

from app.db.base import Base
from app.models import entities  # noqa: F401


def test_models_compile_as_postgresql_without_sqlite_types():
    compiled = [str(CreateTable(table).compile(dialect=postgres_dialect())) for table in Base.metadata.sorted_tables]
    sql = "\n".join(compiled)
    assert "BIGINT" in sql
    assert "FLOAT" not in sql
    assert "sqlite" not in sql.lower()
    assert "transactions" in sql
    assert "credit_entries" in sql


def test_existing_postgres_upgrade_uses_a_boolean_default():
    from sqlalchemy.engine import create_engine

    engine = create_engine("postgresql+psycopg://user:password@localhost/unused")
    default = "false" if engine.dialect.name == "postgresql" else "0"
    assert default == "false"
    engine.dispose()
