import inspect
import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.db.migrate import (
    LOCK_KEY,
    MigrationError,
    MigrationLocked,
    acquire_migration_lock,
    apply_migrations,
    main,
    money_type_action,
    plan_migrations,
    verify_migrations,
)
from app.db.session import engine, install_sqlite_locking
from app.main import app, lifespan
from tests.conftest import add_product, register


OLD_SCHEMA = """
CREATE TABLE users (
    id INTEGER PRIMARY KEY, email VARCHAR(255) NOT NULL, password_hash VARCHAR(255) NOT NULL, created_at DATETIME NOT NULL
);
CREATE TABLE shops (
    id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, name VARCHAR(160) NOT NULL, owner_name VARCHAR(160) NOT NULL,
    phone VARCHAR(20) NOT NULL, category VARCHAR(80) NOT NULL, currency VARCHAR(8) NOT NULL, created_at DATETIME NOT NULL
);
CREATE TABLE products (
    id INTEGER PRIMARY KEY, shop_id INTEGER NOT NULL, name VARCHAR(120) NOT NULL, category VARCHAR(80) NOT NULL,
    unit VARCHAR(20) NOT NULL, stock_millis INTEGER NOT NULL, purchase_price_paisa INTEGER NOT NULL,
    selling_price_paisa INTEGER NOT NULL, low_stock_millis INTEGER NOT NULL,
    created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL
);
CREATE TABLE transactions (
    id INTEGER PRIMARY KEY, shop_id INTEGER NOT NULL, customer_id INTEGER, type VARCHAR(20) NOT NULL,
    status VARCHAR(20) NOT NULL, occurred_on DATE NOT NULL, description VARCHAR(500) NOT NULL,
    total_paisa INTEGER NOT NULL, created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL
);
CREATE TABLE transaction_items (
    id INTEGER PRIMARY KEY, transaction_id INTEGER NOT NULL, product_id INTEGER, product_name VARCHAR(120) NOT NULL,
    unit VARCHAR(20) NOT NULL, quantity_millis INTEGER NOT NULL, unit_price_paisa INTEGER NOT NULL,
    line_total_paisa INTEGER NOT NULL, cost_paisa INTEGER NOT NULL
);
CREATE TABLE stock_movements (
    id INTEGER PRIMARY KEY, shop_id INTEGER NOT NULL, product_id INTEGER NOT NULL, transaction_id INTEGER,
    delta_millis INTEGER NOT NULL, reason VARCHAR(40) NOT NULL, effective BOOLEAN NOT NULL,
    reverses_id INTEGER, created_at DATETIME NOT NULL
);
INSERT INTO users VALUES (1, 'old@example.com', 'hash', '2026-01-01 00:00:00');
INSERT INTO shops VALUES (1, 1, 'Old Shop', 'Noor', '03001234567', 'Grocery', 'PKR', '2026-01-01 00:00:00');
INSERT INTO products VALUES (1, 1, 'Cheeni', 'Grocery', 'kg', 5000, 10000, 15000, 2000, '2026-01-01', '2026-01-01');
INSERT INTO transactions VALUES (1, 1, NULL, 'purchase', 'confirmed', '2026-01-02', 'Old lot', 20000, '2026-01-02', '2026-01-02');
INSERT INTO transaction_items VALUES (1, 1, 1, 'Cheeni', 'kg', 5000, 10000, 20000, 0);
INSERT INTO stock_movements VALUES (1, 1, 1, 1, 5000, 'purchase', 1, NULL, '2026-01-02 00:00:00');
"""


def _file_engine(path: Path):
    target = create_engine("sqlite:///" + path.resolve().as_posix(), connect_args={"check_same_thread": False})
    install_sqlite_locking(target)
    return target


def _snapshot(path: Path):
    connection = sqlite3.connect(path)
    try:
        product = connection.execute(
            "SELECT stock_millis, purchase_price_paisa, selling_price_paisa FROM products WHERE id = 1"
        ).fetchone()
        movement = connection.execute("SELECT delta_millis, reason FROM stock_movements WHERE id = 1").fetchone()
        users = connection.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        shops = connection.execute("SELECT COUNT(*) FROM shops").fetchone()[0]
    finally:
        connection.close()
    return product, movement, users, shops


def test_startup_source_does_not_migrate():
    source = inspect.getsource(lifespan)
    for word in ("apply_migrations", "init_db", "create_all", "backfill", "ALTER", "UPDATE"):
        assert word not in source


def test_opening_the_app_does_not_rewrite_stock(client):
    headers, _ = register(client, email="startup@example.com", shop="Startup Store")
    created = add_product(client, headers, stock_millis=5000, purchase_price_paisa=10000, selling_price_paisa=15000)
    with TestClient(app) as again:
        assert again.get("/api/health").status_code == 200
    stored = client.get(f"/api/products/{created['id']}", headers=headers)
    assert stored.status_code == 200
    assert stored.json()["stock_millis"] == 5000
    assert stored.json()["purchase_price_paisa"] == 10000


def test_ready_does_not_create_a_missing_schema(client):
    from app.db.base import Base

    Base.metadata.drop_all(bind=engine)
    response = client.get("/api/ready")
    assert response.status_code == 503
    assert "migrate" in response.json()["detail"]
    with engine.connect() as connection:
        names = {row[0] for row in connection.execute(text("SELECT name FROM sqlite_master WHERE type = 'table'"))}
    assert "products" not in names
    assert "transactions" not in names


def test_dry_run_leaves_rows_and_schema_unchanged(tmp_path):
    path = tmp_path / "old.db"
    connection = sqlite3.connect(path)
    connection.executescript(OLD_SCHEMA)
    connection.close()
    target = _file_engine(path)
    before = _snapshot(path)
    before_tables = sqlite3.connect(path).execute("SELECT name FROM sqlite_master ORDER BY name").fetchall()
    actions = plan_migrations(target)
    after_tables = sqlite3.connect(path).execute("SELECT name FROM sqlite_master ORDER BY name").fetchall()
    assert before_tables == after_tables
    assert _snapshot(path) == before
    assert any("inventory_cost_paisa" in action for action in actions)
    assert any("baseline" in action for action in actions)
    target.dispose()


def test_migration_preserves_stock_and_is_idempotent(tmp_path):
    path = tmp_path / "old.db"
    connection = sqlite3.connect(path)
    connection.executescript(OLD_SCHEMA)
    connection.close()
    target = _file_engine(path)
    apply_migrations(target)
    apply_migrations(target)
    connection = sqlite3.connect(path)
    product = connection.execute(
        "SELECT name, stock_millis, purchase_price_paisa, selling_price_paisa, inventory_cost_paisa FROM products WHERE id = 1"
    ).fetchone()
    movement = connection.execute(
        "SELECT delta_millis, occurred_on, cost_delta_paisa, reason FROM stock_movements WHERE id = 1"
    ).fetchone()
    baselines = connection.execute("SELECT COUNT(*), COALESCE(SUM(delta_millis), 0) FROM stock_movements WHERE reason = 'baseline'").fetchone()
    users = connection.execute("SELECT email, password_hash FROM users").fetchone()
    shop = connection.execute("SELECT name FROM shops").fetchone()
    versions = connection.execute("SELECT version FROM schema_migrations ORDER BY version").fetchall()
    connection.close()
    assert product == ("Cheeni", 5000, 10000, 15000, 50000)
    assert movement == (5000, "2026-01-02", 20000, "purchase")
    assert baselines == (1, 0)
    assert users == ("old@example.com", "hash")
    assert shop == ("Old Shop",)
    assert [row[0] for row in versions] == [1, 2, 3, 4, 5, 6]
    assert verify_migrations(target) == []
    target.dispose()


def test_second_migration_stops_while_the_sqlite_lock_is_held(tmp_path):
    path = tmp_path / "lock.db"
    target = _file_engine(path)
    holder = target.connect()
    transaction = holder.begin()
    try:
        holder.execute(text("CREATE TABLE lock_probe (id INTEGER)"))
        try:
            apply_migrations(target, lock_timeout_ms=200)
        except MigrationLocked:
            pass
        else:
            raise AssertionError("A second migration must stop while the write lock is held.")
    finally:
        transaction.rollback()
        holder.close()
        target.dispose()


def test_postgres_advisory_lock_is_refused_when_held():
    class Result:
        def scalar(self):
            return False

    class Connection:
        def __init__(self):
            self.dialect = type("Dialect", (), {"name": "postgresql"})()
            self.statement = ""
            self.params = None

        def execute(self, statement, params=None):
            self.statement = str(statement)
            self.params = params
            return Result()

        def commit(self):
            return None

    connection = Connection()
    try:
        acquire_migration_lock(connection)
    except MigrationLocked as exc:
        assert "running" in str(exc)
    else:
        raise AssertionError("A held advisory lock must stop the migration.")
    assert "pg_try_advisory_lock" in connection.statement
    assert connection.params == {"key": LOCK_KEY}


def test_money_widening_accepts_integers_and_refuses_other_types():
    assert money_type_action("integer") == "widen"
    assert money_type_action("int4") == "widen"
    assert money_type_action("bigint") == "skip"
    assert money_type_action("int8") == "skip"
    for kind in ("real", "double precision", "numeric"):
        try:
            money_type_action(kind)
        except MigrationError as exc:
            assert kind in str(exc)
        else:
            raise AssertionError(kind)


def test_production_write_requires_approval(monkeypatch):
    monkeypatch.setattr("app.core.config.get_settings", lambda: type("Settings", (), {"app_env": "production"})())
    assert main([]) == 2


def test_sqlite_session_still_rejects_a_token_without_a_session_row(client):
    from datetime import datetime, timedelta, timezone

    import jwt

    from app.core.config import jwt_secret

    headers, _ = register(client, email="session@example.com")
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    stale = jwt.encode({"sub": "1", "exp": datetime.now(timezone.utc) + timedelta(minutes=5)}, jwt_secret(), algorithm="HS256")
    rejected = client.get("/api/auth/me", headers={"Authorization": f"Bearer {stale}"})
    assert rejected.status_code == 401
