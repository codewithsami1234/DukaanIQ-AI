"""Explicit database migrations.

The API process does not call this module. Run it yourself:

    python -m app.db.migrate --dry-run
    python -m app.db.migrate --verify
    python -m app.db.migrate

When APP_ENV is production, a write requires --approve-production.
Dry-run and verify never write.

Rollback: adding a column or widening INTEGER to BIGINT can be reversed only
before newer, larger values are stored, and only by a restore from backup.
Backfilled costs, dates, and baseline stock rows are not automatically
reversible. Take a Neon branch or a dump before the production run.
"""

from __future__ import annotations

import argparse
import re
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db.base import Base
from app.services.accounting import MONEY_COLUMNS

LOCK_KEY = 872014031
INT8_MIN = -9_223_372_036_854_775_808
INT8_MAX = 9_223_372_036_854_775_807
_IDENT = re.compile(r"^[a-z_]+$")

ALLOWED_TABLES = {
    "users",
    "shops",
    "products",
    "customers",
    "transactions",
    "transaction_revisions",
    "transaction_items",
    "credit_entries",
    "stock_movements",
    "conversations",
    "conversation_messages",
    "ai_suggestions",
    "auth_sessions",
    "schema_migrations",
}

REQUIRED_TABLES = (
    "users",
    "shops",
    "products",
    "customers",
    "transactions",
    "transaction_revisions",
    "transaction_items",
    "credit_entries",
    "stock_movements",
    "auth_sessions",
    "conversations",
    "conversation_messages",
    "ai_suggestions",
)

REQUIRED_COLUMNS = {
    "products": ("inventory_cost_paisa",),
    "transactions": ("voided_on", "refund_of_id"),
    "transaction_items": ("source_item_id", "restore_stock"),
    "credit_entries": ("voided_on",),
    "stock_movements": ("occurred_on", "cost_delta_paisa"),
}


class MigrationError(RuntimeError):
    pass


class MigrationLocked(MigrationError):
    pass


def money_type_action(kind: str) -> str:
    """Decide how a Postgres money column is treated. SQLite does not use this."""
    if kind in {"bigint", "int8"}:
        return "skip"
    if kind in {"integer", "int4", "smallint", "int2"}:
        return "widen"
    raise MigrationError(f"{kind} cannot be converted to BIGINT.")


def apply_migrations(bind, *, lock_timeout_ms: int = 5000) -> None:
    """Apply the ordered steps once. A second run does not rewrite finished data."""
    from app.db.session import ensure_sqlite_parent, install_sqlite_locking
    from app.models import entities  # noqa: F401

    install_sqlite_locking(bind)
    if bind.dialect.name == "sqlite":
        ensure_sqlite_parent(str(bind.url))

    with bind.connect() as connection:
        try:
            acquire_migration_lock(connection, timeout_ms=lock_timeout_ms)
            session = Session(bind=connection)
            try:
                _run_all(session)
                session.commit()
                # SQLite's BEGIN IMMEDIATE is issued outside the Session's own
                # transaction, so commit the connection as well when it is still open.
                if connection.in_transaction():
                    connection.commit()
            except Exception:
                session.rollback()
                if connection.in_transaction():
                    connection.rollback()
                raise
            finally:
                session.close()
        except OperationalError as exc:
            if _is_lock_error(exc):
                raise MigrationLocked("Another migration is running.") from exc
            raise
        finally:
            release_migration_lock(connection)


def plan_migrations(bind) -> list[str]:
    """Read-only list of what apply_migrations would change."""
    from app.models import entities  # noqa: F401

    with bind.connect() as connection:
        actions = _plan(connection)
        connection.rollback()
    return actions


def verify_migrations(bind) -> list[str]:
    """Read-only schema check. An empty list means the database matches the app."""
    with bind.connect() as connection:
        problems = _problems(connection)
        connection.rollback()
    return problems


def schema_problems(connection) -> list[str]:
    """Read-only schema gaps. Does not open a second connection or roll back the caller."""
    return _problems(connection)


def acquire_migration_lock(connection, *, timeout_ms: int = 5000) -> None:
    dialect = connection.dialect.name
    if dialect == "postgresql":
        locked = connection.execute(text("SELECT pg_try_advisory_lock(:key)"), {"key": LOCK_KEY}).scalar()
        connection.commit()
        if not locked:
            raise MigrationLocked("Another migration is running.")
        return
    if dialect == "sqlite":
        connection.exec_driver_sql(f"PRAGMA busy_timeout={int(timeout_ms)}")
        return
    raise MigrationError(f"Unsupported database {dialect}.")


def release_migration_lock(connection) -> None:
    if connection.dialect.name != "postgresql":
        return
    connection.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": LOCK_KEY})
    connection.commit()


def _run_all(session: Session) -> None:
    from app.models import entities  # noqa: F401

    _ensure_migration_table(session)
    # Creating missing tables does not alter or rewrite rows that are already there.
    Base.metadata.create_all(bind=session.connection())
    applied = _applied_versions(session)
    steps = (
        (1, "inventory_cost", _step_inventory_cost),
        (2, "history_columns", _step_history_columns),
        (3, "refund_columns", _step_refund_columns),
        (4, "indexes", _step_indexes),
        (5, "stock_history_backfill", _step_stock_history),
        (6, "widen_money_columns", _step_widen_money),
    )
    for version, name, step in steps:
        if version in applied:
            continue
        step(session)
        _record(session, version, name)
        session.flush()


def _step_inventory_cost(session: Session) -> None:
    """Add the cost column. Existing stock quantities are not changed.

    The carried cost is stock times the stored unit price. It is written only
    when the column is added in this step. A later run sees the column and
    leaves every cost value alone.
    """
    connection = session.connection()
    if "products" not in _table_names(connection):
        return
    if "inventory_cost_paisa" in _column_names(connection, "products"):
        return
    column_type = "BIGINT" if connection.dialect.name == "postgresql" else "INTEGER"
    session.execute(text(f"ALTER TABLE products ADD COLUMN inventory_cost_paisa {column_type} NOT NULL DEFAULT 0"))
    rows = session.execute(text("SELECT id, stock_millis, purchase_price_paisa FROM products")).all()
    for row in rows:
        carried = (int(row.stock_millis) * int(row.purchase_price_paisa)) // 1000
        session.execute(
            text("UPDATE products SET inventory_cost_paisa = :cost WHERE id = :id"),
            {"cost": carried, "id": row.id},
        )


def _step_history_columns(session: Session) -> None:
    connection = session.connection()
    if "transactions" in _table_names(connection):
        _add_column(session, "transactions", "voided_on", "DATE")
    if "credit_entries" in _table_names(connection):
        _add_column(session, "credit_entries", "voided_on", "DATE")
    if "stock_movements" in _table_names(connection):
        _add_column(session, "stock_movements", "occurred_on", "DATE")
        _add_column(session, "stock_movements", "cost_delta_paisa", "BIGINT")


def _step_refund_columns(session: Session) -> None:
    connection = session.connection()
    if "transactions" in _table_names(connection):
        _add_column(session, "transactions", "refund_of_id", "INTEGER")
    if "transaction_items" in _table_names(connection):
        _add_column(session, "transaction_items", "source_item_id", "INTEGER")
        default = "false" if connection.dialect.name == "postgresql" else "0"
        _add_column(session, "transaction_items", "restore_stock", f"BOOLEAN NOT NULL DEFAULT {default}")


def _step_indexes(session: Session) -> None:
    statements = (
        "CREATE INDEX IF NOT EXISTS ix_credit_shop_customer_date ON credit_entries (shop_id, customer_id, occurred_on)",
        "CREATE INDEX IF NOT EXISTS ix_stock_shop_date ON stock_movements (shop_id, occurred_on)",
        "CREATE INDEX IF NOT EXISTS ix_tx_shop_date_status ON transactions (shop_id, occurred_on, status)",
    )
    for statement in statements:
        session.execute(text(statement))


def _step_stock_history(session: Session) -> None:
    _backfill_history(session)


def _step_widen_money(session: Session) -> None:
    connection = session.connection()
    for table, column in MONEY_COLUMNS:
        if table not in _table_names(connection) or column not in _column_names(connection, table):
            continue
        _assert_money_fits(session, table, column)
        if connection.dialect.name != "postgresql":
            continue
        kind = _postgres_type(connection, table, column)
        try:
            action = money_type_action(kind)
        except MigrationError as exc:
            raise MigrationError(f"{table}.{column} is {kind}. Refusing to convert it to BIGINT.") from exc
        if action == "skip":
            continue
        session.execute(text(f'ALTER TABLE "{table}" ALTER COLUMN "{column}" TYPE BIGINT'))


def _backfill_history(session: Session) -> None:
    """Fill null history fields. Stock deltas and product quantities stay as stored."""
    from app.core.dates import business_date, today
    from app.models.entities import Product, StockMovement

    connection = session.connection()
    if "stock_movements" not in _table_names(connection):
        return
    if "occurred_on" not in _column_names(connection, "stock_movements"):
        return
    movements = session.query(StockMovement).all()
    for movement in movements:
        if movement.occurred_on is None:
            if movement.transaction is not None and movement.reason in {"purchase", "sale", "credit_sale"}:
                movement.occurred_on = movement.transaction.occurred_on
            elif isinstance(movement.created_at, datetime):
                movement.occurred_on = business_date(movement.created_at)
            else:
                movement.occurred_on = today()
    session.flush()
    grouped: dict[tuple[int, int], list] = {}
    for movement in movements:
        if movement.transaction_id is None or movement.reverses_id is not None:
            continue
        grouped.setdefault((movement.transaction_id, movement.product_id), []).append(movement)
    for rows in grouped.values():
        rows.sort(key=lambda row: row.id)
        items = [item for item in rows[0].transaction.items if item.product_id == rows[0].product_id]
        for row, item in zip(rows, items, strict=False):
            if row.cost_delta_paisa is not None:
                continue
            if row.reason == "purchase":
                row.cost_delta_paisa = item.line_total_paisa
            elif row.reason in {"sale", "credit_sale"}:
                row.cost_delta_paisa = -item.cost_paisa
    session.flush()
    for movement in movements:
        if movement.cost_delta_paisa is not None or movement.reverses_id is None:
            continue
        original = session.get(StockMovement, movement.reverses_id)
        if original is not None and original.cost_delta_paisa is not None:
            movement.cost_delta_paisa = -original.cost_delta_paisa
    session.flush()
    baseline_day = today()
    for product in session.query(Product).all():
        known = sum(row.cost_delta_paisa or 0 for row in session.query(StockMovement).filter(StockMovement.product_id == product.id).all())
        residual = int(product.inventory_cost_paisa) - int(known)
        if residual == 0:
            continue
        already = (
            session.query(StockMovement)
            .filter(StockMovement.product_id == product.id, StockMovement.reason == "baseline")
            .first()
        )
        if already is not None:
            continue
        session.add(
            StockMovement(
                shop_id=product.shop_id,
                product_id=product.id,
                delta_millis=0,
                cost_delta_paisa=residual,
                occurred_on=baseline_day,
                reason="baseline",
                effective=True,
            )
        )
    session.flush()


def _plan(connection) -> list[str]:
    actions = ["create any missing tables from the current models without changing existing rows"]
    tables = _table_names(connection)
    if "products" in tables and "inventory_cost_paisa" not in _column_names(connection, "products"):
        count = connection.execute(text("SELECT COUNT(*) FROM products")).scalar()
        actions.append(f"add products.inventory_cost_paisa and set it from stock times unit cost on {int(count)} products")
    for table, column, ddl in (
        ("transactions", "voided_on", "DATE"),
        ("credit_entries", "voided_on", "DATE"),
        ("stock_movements", "occurred_on", "DATE"),
        ("stock_movements", "cost_delta_paisa", "BIGINT"),
        ("transactions", "refund_of_id", "INTEGER"),
        ("transaction_items", "source_item_id", "INTEGER"),
        ("transaction_items", "restore_stock", "BOOLEAN NOT NULL DEFAULT 0"),
    ):
        if table in tables and column not in _column_names(connection, table):
            actions.append(f"add {table}.{column} {ddl}")
    if "stock_movements" in tables:
        columns = _column_names(connection, "stock_movements")
        if "occurred_on" not in columns:
            pending_dates = int(connection.execute(text("SELECT COUNT(*) FROM stock_movements")).scalar() or 0)
        else:
            pending_dates = int(connection.execute(text("SELECT COUNT(*) FROM stock_movements WHERE occurred_on IS NULL")).scalar() or 0)
        if "cost_delta_paisa" not in columns:
            pending_costs = int(connection.execute(text("SELECT COUNT(*) FROM stock_movements")).scalar() or 0)
        else:
            pending_costs = int(connection.execute(text("SELECT COUNT(*) FROM stock_movements WHERE cost_delta_paisa IS NULL")).scalar() or 0)
        if pending_dates:
            actions.append(f"fill occurred_on on {pending_dates} stock movements from the stored transaction or created time")
        if pending_costs:
            actions.append(f"fill cost_delta_paisa on {pending_costs} stock movements from the stored line cost")
        baselines = _baseline_candidates(connection)
        if baselines:
            actions.append(f"may insert {baselines} baseline stock movements with zero quantity where cost does not add up")
    if connection.dialect.name == "postgresql":
        for table, column in MONEY_COLUMNS:
            if table not in tables or column not in _column_names(connection, table):
                continue
            kind = _postgres_type(connection, table, column)
            if kind in {"integer", "int4", "smallint", "int2"}:
                actions.append(f"widen {table}.{column} from {kind} to BIGINT after checking the stored values")
    applied = _applied_versions(connection) if "schema_migrations" in tables else set()
    pending = [name for version, name in ((1, "inventory_cost"), (2, "history_columns"), (3, "refund_columns"), (4, "indexes"), (5, "stock_history_backfill"), (6, "widen_money_columns")) if version not in applied]
    if not pending:
        return ["no pending migration steps"]
    return actions


def _baseline_candidates(connection) -> int:
    if "products" not in _table_names(connection) or "stock_movements" not in _table_names(connection):
        return 0
    product_columns = _column_names(connection, "products")
    movement_columns = _column_names(connection, "stock_movements")
    if "inventory_cost_paisa" not in product_columns:
        products = connection.execute(text("SELECT id, stock_millis, purchase_price_paisa FROM products")).all()
        costs = {row.id: (int(row.stock_millis) * int(row.purchase_price_paisa)) // 1000 for row in products}
    else:
        products = connection.execute(text("SELECT id, inventory_cost_paisa FROM products")).all()
        costs = {row.id: int(row.inventory_cost_paisa) for row in products}
    if "cost_delta_paisa" not in movement_columns:
        return sum(1 for cost in costs.values() if cost != 0)
    known_rows = connection.execute(text("SELECT product_id, cost_delta_paisa, reason FROM stock_movements")).all()
    known: dict[int, int] = {}
    has_baseline: set[int] = set()
    for row in known_rows:
        known[row.product_id] = known.get(row.product_id, 0) + int(row.cost_delta_paisa or 0)
        if row.reason == "baseline":
            has_baseline.add(row.product_id)
    return sum(1 for product_id, cost in costs.items() if cost - known.get(product_id, 0) != 0 and product_id not in has_baseline)


def _problems(connection) -> list[str]:
    problems = []
    tables = _table_names(connection)
    for table in REQUIRED_TABLES:
        if table not in tables:
            problems.append(f"missing table {table}")
    for table, columns in REQUIRED_COLUMNS.items():
        if table not in tables:
            continue
        present = _column_names(connection, table)
        for column in columns:
            if column not in present:
                problems.append(f"missing column {table}.{column}")
    if connection.dialect.name == "postgresql":
        for table, column in MONEY_COLUMNS:
            if table not in tables or column not in _column_names(connection, table):
                continue
            kind = _postgres_type(connection, table, column)
            if kind not in {"bigint", "int8"}:
                problems.append(f"{table}.{column} is {kind}, expected bigint")
    return problems


def _ensure_migration_table(session: Session) -> None:
    session.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                name VARCHAR(120) NOT NULL,
                applied_at VARCHAR(40) NOT NULL
            )
            """
        )
    )
    session.flush()


def _applied_versions(source) -> set[int]:
    rows = source.execute(text("SELECT version FROM schema_migrations")).all()
    return {int(row[0]) for row in rows}


def _record(session: Session, version: int, name: str) -> None:
    session.execute(
        text("INSERT INTO schema_migrations (version, name, applied_at) VALUES (:version, :name, :applied_at)"),
        {"version": version, "name": name, "applied_at": datetime.now(timezone.utc).isoformat()},
    )


def _add_column(session: Session, table: str, column: str, ddl: str) -> None:
    _check_ident(table)
    _check_ident(column)
    connection = session.connection()
    if column in _column_names(connection, table):
        return
    session.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))


def _assert_money_fits(session: Session, table: str, column: str) -> None:
    _check_ident(table)
    _check_ident(column)
    low, high = session.execute(text(f'SELECT MIN("{column}"), MAX("{column}") FROM "{table}"')).one()
    if low is None or high is None:
        return
    if int(low) < INT8_MIN or int(high) > INT8_MAX:
        raise MigrationError(f"{table}.{column} has a value outside BIGINT.")


def _postgres_type(connection, table: str, column: str) -> str:
    kind = connection.execute(
        text(
            """
            SELECT data_type FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = :table AND column_name = :column
            """
        ),
        {"table": table, "column": column},
    ).scalar()
    return str(kind or "unknown")


def _table_names(connection) -> set[str]:
    if connection.dialect.name == "sqlite":
        rows = connection.execute(text("SELECT name FROM sqlite_master WHERE type = 'table'")).all()
        return {str(row[0]) for row in rows}
    rows = connection.execute(
        text(
            """
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
            """
        )
    ).all()
    return {str(row[0]) for row in rows}


def _column_names(connection, table: str) -> set[str]:
    _check_ident(table)
    if connection.dialect.name == "sqlite":
        rows = connection.execute(text(f"PRAGMA table_info({table})")).all()
        return {str(row[1]) for row in rows}
    rows = connection.execute(
        text(
            """
            SELECT column_name FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = :table
            """
        ),
        {"table": table},
    ).all()
    return {str(row[0]) for row in rows}


def _check_ident(name: str) -> None:
    if name not in ALLOWED_TABLES and not _IDENT.fullmatch(name):
        raise MigrationError("Unexpected database identifier.")
    if not _IDENT.fullmatch(name):
        raise MigrationError("Unexpected database identifier.")


def _is_lock_error(exc: OperationalError) -> bool:
    message = str(exc).lower()
    return "locked" in message or "busy" in message


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Apply DukaanIQ database migrations. The API does not do this at startup.")
    parser.add_argument("--dry-run", action="store_true", help="Show pending changes and do not write.")
    parser.add_argument("--verify", action="store_true", help="Check the schema and do not write.")
    parser.add_argument(
        "--approve-production",
        action="store_true",
        help="Allow a write when APP_ENV=production. Dry-run and verify do not need this flag.",
    )
    args = parser.parse_args(argv)
    if args.dry_run and args.verify:
        print("Choose either --dry-run or --verify.")
        return 2

    from app.core.config import get_settings
    from app.db.session import engine

    writing = not args.dry_run and not args.verify
    if writing and get_settings().app_env.strip().lower() == "production" and not args.approve_production:
        print("Refusing to write while APP_ENV=production. Back up the database, then re-run with --approve-production.")
        return 2
    if args.verify:
        problems = verify_migrations(engine)
        if problems:
            print("Schema check failed:")
            for problem in problems:
                print(f"- {problem}")
            return 1
        print("Schema check passed.")
        return 0
    if args.dry_run:
        for action in plan_migrations(engine):
            print(f"- {action}")
        return 0
    apply_migrations(engine)
    problems = verify_migrations(engine)
    if problems:
        print("Migration finished, but the schema check failed:")
        for problem in problems:
            print(f"- {problem}")
        return 1
    print("Migration finished and the schema check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
