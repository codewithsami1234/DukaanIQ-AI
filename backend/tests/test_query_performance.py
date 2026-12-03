from datetime import timedelta

from sqlalchemy import event, text

from app.db.session import SessionLocal, engine
from app.services.accounting import inventory_position, outstanding_paisa
from tests.conftest import add_product, register


def test_udhaar_and_inventory_totals_match_the_entry_walk(client):
    headers, body = register(client, email="perf@example.com")
    other, _ = register(client, email="perf-other@example.com", shop="Other")
    today = client.get("/api/dashboard/summary", headers=headers).json()["as_of"]
    from datetime import date

    current = date.fromisoformat(today)
    earlier = current - timedelta(days=2)
    yesterday = current - timedelta(days=1)
    product = add_product(client, headers, stock_millis=0, purchase_price_paisa=0, low_stock_millis=0)
    purchase = client.post(
        "/api/transactions",
        headers=headers,
        json={
            "type": "purchase",
            "occurred_on": earlier.isoformat(),
            "items": [
                {"product_id": product["id"], "product_name": "Cheeni", "unit": "kg", "quantity_millis": 10000, "line_total_paisa": 100000}
            ],
        },
    )
    assert purchase.status_code == 201, purchase.text
    sale = client.post(
        "/api/transactions",
        headers=headers,
        json={
            "type": "sale",
            "occurred_on": earlier.isoformat(),
            "items": [
                {"product_id": product["id"], "product_name": "Cheeni", "unit": "kg", "quantity_millis": 4000, "line_total_paisa": 60000}
            ],
        },
    )
    assert sale.status_code == 201, sale.text
    customers = []
    for index in range(20):
        created = client.post(
            "/api/customers",
            headers=headers,
            json={"name": f"Customer {index}", "phone": f"0300{index:07d}"},
        )
        assert created.status_code == 201, created.text
        customers.append(created.json())
        credit = client.post(
            "/api/transactions",
            headers=headers,
            json={
                "type": "credit",
                "customer_id": created.json()["id"],
                "occurred_on": earlier.isoformat(),
                "amount_paisa": 10000,
            },
        )
        assert credit.status_code == 201, credit.text
        if index < 10:
            repayment = client.post(
                "/api/transactions",
                headers=headers,
                json={
                    "type": "repayment",
                    "customer_id": created.json()["id"],
                    "occurred_on": yesterday.isoformat(),
                    "amount_paisa": 4000,
                },
            )
            assert repayment.status_code == 201, repayment.text

    expected_today = 20 * 10000 - 10 * 4000
    expected_earlier = 20 * 10000
    walked = 0
    for customer in customers:
        ledger = client.get(f"/api/customers/{customer['id']}/ledger", headers=headers).json()
        walked += ledger["outstanding_paisa"]
    assert walked == expected_today
    dashboard = client.get(f"/api/dashboard/summary?as_of={current.isoformat()}", headers=headers).json()
    assert dashboard["outstanding_paisa"] == expected_today
    earlier_report = client.get(f"/api/reports/daily?day={earlier.isoformat()}", headers=headers).json()
    assert earlier_report["outstanding_paisa"] == expected_earlier
    assert earlier_report["inventory_valuation_paisa"] == 60000
    assert earlier_report["sales_paisa"] == 60000
    listed = client.get("/api/customers", headers=headers).json()
    assert sum(row["outstanding_paisa"] for row in listed["items"]) == expected_today
    assert client.get("/api/dashboard/summary", headers=other).json()["outstanding_paisa"] == 0

    statements: list[str] = []

    def capture(_conn, _cursor, statement, _parameters, _context, _executemany):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", capture)
    db = SessionLocal()
    try:
        assert outstanding_paisa(db, body["shop"]["id"], as_of=current) == expected_today
        assert outstanding_paisa(db, body["shop"]["id"], as_of=earlier) == expected_earlier
        value, quantities = inventory_position(db, body["shop"]["id"], earlier)
        assert value == 60000
        assert quantities[product["id"]] == 6000
        credit_sql = [statement for statement in statements if "credit_entries" in statement.lower()]
        stock_sql = [statement for statement in statements if "stock_movements" in statement.lower()]
        assert credit_sql and all("sum(" in statement.lower() for statement in credit_sql)
        assert stock_sql and all("sum(" in statement.lower() for statement in stock_sql)
        plan = db.execute(
            text(
                "EXPLAIN QUERY PLAN SELECT SUM(amount_paisa) FROM credit_entries "
                "WHERE shop_id = :shop AND customer_id = :customer AND occurred_on <= :day"
            ),
            {"shop": body["shop"]["id"], "customer": customers[0]["id"], "day": earlier.isoformat()},
        ).all()
        plan_text = " ".join(str(row) for row in plan)
        indexes = [row[0] for row in db.execute(text("SELECT name FROM sqlite_master WHERE type = 'index'")).all()]
        assert "ix_credit_shop_customer_date" in indexes
        assert "ix_stock_shop_date" in indexes
        assert "ix_credit_shop_customer_date" in plan_text
    finally:
        event.remove(engine, "before_cursor_execute", capture)
        db.close()
