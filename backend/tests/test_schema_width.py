import sqlite3
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.db.migrate import apply_migrations
from app.models.entities import Product
from app.services.accounting import MONEY_COLUMNS, bigint_alter_statements
from tests.conftest import register


def test_money_columns_are_widened_with_bigint_not_floats():
    statements = bigint_alter_statements()
    rendered = "\n".join(statements)
    for table, column in MONEY_COLUMNS:
        assert f"ALTER TABLE {table} ALTER COLUMN {column} TYPE BIGINT" in rendered
    assert "FLOAT" not in rendered
    assert "REAL" not in rendered
    assert "DOUBLE" not in rendered


def test_sqlite_keeps_a_value_above_the_32_bit_limit(client):
    headers, _ = register(client, email="bigint@example.com")
    created = client.post(
        "/api/products",
        json={
            "name": "Bulk",
            "category": "Grocery",
            "unit": "kg",
            "stock_millis": 1000,
            "purchase_price_paisa": 3_000_000_000,
            "selling_price_paisa": 3_000_000_000,
            "low_stock_millis": 0,
        },
        headers=headers,
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["purchase_price_paisa"] == 3_000_000_000
    assert body["stock_millis"] == 1000
    stored = client.get(f"/api/products/{body['id']}", headers=headers).json()
    assert stored["purchase_price_paisa"] == 3_000_000_000


def test_old_sqlite_schema_gains_history_columns_without_losing_rows(tmp_path):
    path = Path(tmp_path) / "old.db"
    connection = sqlite3.connect(path)
    connection.executescript(
        """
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
            inventory_cost_paisa INTEGER NOT NULL, selling_price_paisa INTEGER NOT NULL, low_stock_millis INTEGER NOT NULL,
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
        INSERT INTO users VALUES (1, 'old@example.com', 'x', '2026-01-01 00:00:00');
        INSERT INTO shops VALUES (1, 1, 'Old Shop', 'Noor', '03001234567', 'Grocery', 'PKR', '2026-01-01 00:00:00');
        INSERT INTO products VALUES (1, 1, 'Cheeni', 'Grocery', 'kg', 10000, 10000, 100000, 15000, 2000, '2026-01-01', '2026-01-01');
        INSERT INTO transactions VALUES (1, 1, NULL, 'purchase', 'confirmed', '2026-01-02', 'Old lot', 100000, '2026-01-02', '2026-01-02');
        INSERT INTO transaction_items VALUES (1, 1, 1, 'Cheeni', 'kg', 10000, 10000, 100000, 0);
        INSERT INTO stock_movements VALUES (1, 1, 1, 1, 10000, 'purchase', 1, NULL, '2026-01-02 00:00:00');
        """
    )
    connection.commit()
    connection.close()

    engine = create_engine("sqlite:///" + path.resolve().as_posix())
    apply_migrations(engine)
    apply_migrations(engine)

    connection = sqlite3.connect(path)
    columns = {row[1] for row in connection.execute("PRAGMA table_info(stock_movements)")}
    product = connection.execute("SELECT name, selling_price_paisa, inventory_cost_paisa FROM products WHERE id = 1").fetchone()
    movement = connection.execute("SELECT occurred_on, cost_delta_paisa, reason FROM stock_movements WHERE id = 1").fetchone()
    baselines = connection.execute("SELECT COUNT(*) FROM stock_movements WHERE reason = 'baseline'").fetchone()[0]
    voided = connection.execute("PRAGMA table_info(transactions)").fetchall()
    connection.close()
    assert "occurred_on" in columns
    assert "cost_delta_paisa" in columns
    assert "voided_on" in {row[1] for row in voided}
    assert product == ("Cheeni", 15000, 100000)
    assert movement[0] == "2026-01-02"
    assert movement[1] == 100000
    assert movement[2] == "purchase"
    assert baselines == 0

    Session = sessionmaker(bind=engine)
    db = Session()
    assert db.get(Product, 1).name == "Cheeni"
    db.close()
    with engine.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM products")).scalar() == 1
