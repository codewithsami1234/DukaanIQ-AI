import jwt

from tests.conftest import add_product, register


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_register_does_not_create_a_session(client):
    created = client.post(
        "/api/auth/register",
        json={
            "email": "fresh@example.com",
            "password": "password123",
            "shop_name": "Fresh Shop",
            "owner_name": "Noor Ahmed",
            "phone": "03001234567",
            "category": "Grocery",
            "currency": "PKR",
        },
    )
    assert created.status_code == 201, created.text
    assert created.json()["shop"]["name"] == "Fresh Shop"
    assert "access_token" not in created.json()
    assert client.get("/api/auth/me").status_code == 401
    denied = client.post("/api/auth/login", json={"email": "fresh@example.com", "password": "wrong-password"})
    assert denied.status_code == 401
    assert client.get("/api/auth/me").status_code == 401
    signed_in = client.post("/api/auth/login", json={"email": "fresh@example.com", "password": "password123"})
    assert signed_in.status_code == 200
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {signed_in.json()['access_token']}"})
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "fresh@example.com"


def test_register_login_and_me(client):
    headers, body = register(client)
    assert body["shop"]["name"] == "Noor General Store"
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "owner@example.com"

    bad = client.post("/api/auth/login", json={"email": "owner@example.com", "password": "wrong-password"})
    assert bad.status_code == 401

    good = client.post("/api/auth/login", json={"email": "owner@example.com", "password": "password123"})
    assert good.status_code == 200
    assert good.json()["access_token"]


def test_duplicate_email_and_short_password(client):
    register(client)
    again = client.post(
        "/api/auth/register",
        json={
            "email": "owner@example.com",
            "password": "password123",
            "shop_name": "Other Shop",
            "owner_name": "Sara",
            "phone": "03007654321",
            "category": "Grocery",
            "currency": "PKR",
        },
    )
    assert again.status_code == 409
    short = client.post(
        "/api/auth/register",
        json={
            "email": "new@example.com",
            "password": "short",
            "shop_name": "New Shop",
            "owner_name": "Sara",
            "phone": "03007654321",
            "category": "Grocery",
            "currency": "PKR",
        },
    )
    assert short.status_code == 422


def test_dashboard_requires_auth_and_starts_empty(client):
    assert client.get("/api/dashboard/summary").status_code == 401
    headers, _body = register(client)
    summary = client.get("/api/dashboard/summary", headers=headers).json()
    assert summary["sales_paisa"] == 0
    assert summary["expenses_paisa"] == 0
    assert summary["profit_paisa"] == 0
    assert summary["outstanding_paisa"] == 0
    assert summary["product_count"] == 0
    assert summary["has_any_transactions"] is False


def test_shop_isolation(client):
    headers_a, _ = register(client, email="a@example.com", shop="Shop A")
    headers_b, _ = register(client, email="b@example.com", shop="Shop B")
    product = add_product(client, headers_a, name="Flour")
    assert client.get(f"/api/products/{product['id']}", headers=headers_b).status_code == 404
    customer = client.post("/api/customers", json={"name": "Ali", "phone": "03001112233"}, headers=headers_a)
    assert customer.status_code == 201
    stolen = client.post(
        "/api/credits",
        json={
            "customer_id": customer.json()["id"],
            "direction": "given",
            "amount_paisa": 10000,
            "occurred_on": "2026-11-27",
            "note": "nope",
        },
        headers=headers_b,
    )
    assert stolen.status_code == 404
    dash_b = client.get("/api/dashboard/summary", headers=headers_b).json()
    assert dash_b["outstanding_paisa"] == 0
    assert dash_b["product_count"] == 0


def test_profit_excludes_purchases_and_cash_credit(client):
    headers, _ = register(client)
    as_of = client.get("/api/dashboard/summary", headers=headers).json()["as_of"]
    product = add_product(client, headers, name="Cheeni", unit="kg", purchase_price_paisa=10000, stock_millis=0)
    purchase = client.post(
        "/api/transactions",
        json={
            "type": "purchase",
            "occurred_on": as_of,
            "description": "Stock",
            "items": [
                {
                    "product_id": product["id"],
                    "product_name": "Cheeni",
                    "unit": "kg",
                    "quantity_millis": 10000,
                    "line_total_paisa": 100000,
                }
            ],
        },
        headers=headers,
    )
    assert purchase.status_code == 201, purchase.text
    sale = client.post(
        "/api/transactions",
        json={
            "type": "sale",
            "occurred_on": as_of,
            "description": "Counter sale",
            "items": [
                {
                    "product_id": product["id"],
                    "product_name": "Cheeni",
                    "unit": "kg",
                    "quantity_millis": 4000,
                    "line_total_paisa": 60000,
                }
            ],
        },
        headers=headers,
    )
    assert sale.status_code == 201, sale.text
    assert sale.json()["items"][0]["cost_paisa"] == 40000
    expense = client.post(
        "/api/transactions",
        json={"type": "expense", "occurred_on": as_of, "description": "Bijli bill", "amount_paisa": 5000},
        headers=headers,
    )
    assert expense.status_code == 201, expense.text
    customer = client.post("/api/customers", json={"name": "Ali", "phone": "03001112233"}, headers=headers).json()
    credit = client.post(
        "/api/credits",
        json={"customer_id": customer["id"], "direction": "given", "amount_paisa": 200000, "occurred_on": as_of, "note": "Cash udhaar"},
        headers=headers,
    )
    assert credit.status_code == 201, credit.text
    repay = client.post(
        "/api/credits",
        json={"customer_id": customer["id"], "direction": "repayment", "amount_paisa": 50000, "occurred_on": as_of, "note": "Partial"},
        headers=headers,
    )
    assert repay.status_code == 201, repay.text
    too_much = client.post(
        "/api/credits",
        json={"customer_id": customer["id"], "direction": "repayment", "amount_paisa": 160000, "occurred_on": as_of, "note": "Too much"},
        headers=headers,
    )
    assert too_much.status_code == 400

    report = client.get(f"/api/reports/daily?day={as_of}", headers=headers)
    assert report.status_code == 200, report.text
    body = report.json()
    assert body["sales_paisa"] == 60000
    assert body["cogs_paisa"] == 40000
    assert body["expenses_paisa"] == 5000
    assert body["purchases_paisa"] == 100000
    assert body["profit_paisa"] == 15000
    assert body["outstanding_paisa"] == 150000
    assert body["inventory_valuation_paisa"] == 60000

    stock = client.get(f"/api/products/{product['id']}", headers=headers).json()
    assert stock["stock_millis"] == 6000

    negative = client.post(
        "/api/transactions",
        json={
            "type": "sale",
            "occurred_on": as_of,
            "items": [
                {
                    "product_id": product["id"],
                    "product_name": "Cheeni",
                    "unit": "kg",
                    "quantity_millis": 7000,
                    "line_total_paisa": 90000,
                }
            ],
        },
        headers=headers,
    )
    assert negative.status_code == 400
    assert client.get(f"/api/products/{product['id']}", headers=headers).json()["stock_millis"] == 6000


def test_edit_and_void_reconcile_stock(client):
    headers, _ = register(client)
    as_of = client.get("/api/dashboard/summary", headers=headers).json()["as_of"]
    product = add_product(client, headers, stock_millis=10000, purchase_price_paisa=10000)
    created = client.post(
        "/api/transactions",
        json={
            "type": "sale",
            "occurred_on": as_of,
            "items": [
                {"product_id": product["id"], "product_name": "Cheeni", "unit": "kg", "quantity_millis": 4000, "line_total_paisa": 60000}
            ],
        },
        headers=headers,
    ).json()
    edited = client.patch(
        f"/api/transactions/{created['id']}",
        json={
            "type": "sale",
            "occurred_on": as_of,
            "items": [
                {"product_id": product["id"], "product_name": "Cheeni", "unit": "kg", "quantity_millis": 2000, "line_total_paisa": 30000}
            ],
        },
        headers=headers,
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["total_paisa"] == 30000
    assert client.get(f"/api/products/{product['id']}", headers=headers).json()["stock_millis"] == 8000

    blocked = client.post(
        "/api/transactions",
        json={
            "type": "purchase",
            "occurred_on": as_of,
            "items": [
                {"product_id": product["id"], "product_name": "Cheeni", "unit": "kg", "quantity_millis": 1000, "line_total_paisa": 10000}
            ],
        },
        headers=headers,
    )
    assert blocked.status_code == 201
    # Selling the purchased unit, then deleting the purchase must be refused.
    client.post(
        "/api/transactions",
        json={
            "type": "sale",
            "occurred_on": as_of,
            "items": [
                {"product_id": product["id"], "product_name": "Cheeni", "unit": "kg", "quantity_millis": 9000, "line_total_paisa": 100000}
            ],
        },
        headers=headers,
    )
    # Stock was 8000 + 1000 = 9000, sale of 9000 leaves 0. Deleting the purchase of 1000 would go negative.
    refused = client.delete(f"/api/transactions/{blocked.json()['id']}", headers=headers)
    assert refused.status_code == 400
    voided = client.delete(f"/api/transactions/{created['id']}", headers=headers)
    assert voided.status_code == 200
    assert voided.json()["status"] == "void"
    # Original sale of 2000 (after edit) is reversed, stock returns to 2000.
    assert client.get(f"/api/products/{product['id']}", headers=headers).json()["stock_millis"] == 2000


def test_credit_sale_hits_revenue_stock_and_ledger(client):
    headers, _ = register(client)
    as_of = client.get("/api/dashboard/summary", headers=headers).json()["as_of"]
    product = add_product(client, headers, name="Oil", unit="bottle", stock_millis=5000, purchase_price_paisa=10000)
    customer = client.post("/api/customers", json={"name": "Ali", "phone": "03001112233"}, headers=headers).json()
    created = client.post(
        "/api/transactions",
        json={
            "type": "credit",
            "customer_id": customer["id"],
            "occurred_on": as_of,
            "items": [
                {"product_id": product["id"], "product_name": "Oil", "unit": "bottle", "quantity_millis": 2000, "line_total_paisa": 30000}
            ],
        },
        headers=headers,
    )
    assert created.status_code == 201, created.text
    report = client.get(f"/api/reports/daily?day={as_of}", headers=headers).json()
    assert report["sales_paisa"] == 30000
    assert report["cogs_paisa"] == 20000
    assert report["profit_paisa"] == 10000
    assert report["outstanding_paisa"] == 30000
    assert client.get(f"/api/products/{product['id']}", headers=headers).json()["stock_millis"] == 3000
    ledger = client.get(f"/api/customers/{customer['id']}/ledger", headers=headers).json()
    assert ledger["outstanding_paisa"] == 30000
    assert ledger["entries"][0]["direction"] == "given"


def test_ai_parse_does_not_save_until_confirm(client):
    headers, _ = register(client)
    add_product(client, headers, name="Cheeni", unit="kg", stock_millis=10000, purchase_price_paisa=10000)
    add_product(client, headers, name="Oil", unit="bottle", stock_millis=5000, purchase_price_paisa=20000)
    parsed = client.post(
        "/api/ai/parse",
        json={"text": "Aaj 5 kilo cheeni 750 rupay ki biki aur 2 oil bottles 1200 rupay ki biki."},
        headers=headers,
    )
    assert parsed.status_code == 200, parsed.text
    draft = parsed.json()["draft"]
    assert draft["recognized"] is True
    assert len(draft["items"]) == 2
    assert all(item["product_id"] for item in draft["items"])
    assert client.get("/api/transactions", headers=headers).json()["total"] == 0

    confirmed = client.post(
        "/api/transactions",
        json={
            "type": draft["type"],
            "occurred_on": draft["occurred_on"],
            "description": draft["description"],
            "suggestion_id": parsed.json()["suggestion_id"],
            "items": [
                {
                    "product_id": item["product_id"],
                    "product_name": item["product_name"],
                    "unit": item["unit"],
                    "quantity_millis": item["quantity_millis"],
                    "line_total_paisa": item["line_total_paisa"],
                }
                for item in draft["items"]
            ],
        },
        headers=headers,
    )
    assert confirmed.status_code == 201, confirmed.text
    assert confirmed.json()["total_paisa"] == 195000
    summary = client.get("/api/dashboard/summary", headers=headers).json()
    assert summary["sales_paisa"] == 195000
    cheeni = client.get("/api/products?q=Cheeni", headers=headers).json()["items"][0]
    assert cheeni["stock_millis"] == 5000
    again = client.post(
        "/api/transactions",
        json={
            "type": "expense",
            "occurred_on": draft["occurred_on"],
            "description": "should fail",
            "amount_paisa": 100,
            "suggestion_id": parsed.json()["suggestion_id"],
        },
        headers=headers,
    )
    assert again.status_code == 409


def test_clarification_and_insights_use_records(client):
    headers, _ = register(client)
    vague = client.post("/api/ai/parse", json={"text": "5 cheeni biki"}, headers=headers)
    assert vague.json()["draft"]["recognized"] is False
    assert vague.json()["suggestion_id"] is None
    assert client.get("/api/transactions", headers=headers).json()["total"] == 0

    unknown = client.post("/api/ai/ask", json={"question": "What is the weather?"}, headers=headers)
    assert unknown.status_code == 200
    assert unknown.json()["data_available"] is False
    assert unknown.json()["facts"] == []

    as_of = client.get("/api/dashboard/summary", headers=headers).json()["as_of"]
    product = add_product(client, headers, name="Bread", unit="piece", stock_millis=2000, low_stock_millis=5000, purchase_price_paisa=3000)
    client.post(
        "/api/transactions",
        json={
            "type": "sale",
            "occurred_on": as_of,
            "items": [
                {"product_id": product["id"], "product_name": "Bread", "unit": "piece", "quantity_millis": 10000, "line_total_paisa": 50000}
            ],
        },
        headers=headers,
    )
    # Sale of 10 bread from stock 2 fails. Use a smaller quantity that exists.
    assert client.get(f"/api/products/{product['id']}", headers=headers).json()["stock_millis"] == 2000

    earned = client.post("/api/ai/ask", json={"question": "How much did I earn today?"}, headers=headers).json()
    assert earned["data_available"] is True
    assert earned["facts"][0]["paisa"] == 0

    client.post(
        "/api/transactions",
        json={
            "type": "sale",
            "occurred_on": as_of,
            "items": [
                {"product_id": product["id"], "product_name": "Bread", "unit": "piece", "quantity_millis": 1000, "line_total_paisa": 50000}
            ],
        },
        headers=headers,
    )
    earned = client.post("/api/ai/ask", json={"question": "How much did I earn today?"}, headers=headers).json()
    sales = next(fact["paisa"] for fact in earned["facts"] if fact["label"] == "Sales")
    profit = next(fact["paisa"] for fact in earned["facts"] if fact["label"] == "Estimated profit")
    assert sales == 50000
    assert profit == 47000
    assert "500.00" in earned["answer"] or "Rs 500.00" in earned["answer"]

    top = client.post("/api/ai/ask", json={"question": "Which product sold the most this week?"}, headers=headers).json()
    assert top["facts"][0]["text"] == "Bread"
    restock = client.post("/api/ai/ask", json={"question": "Which products need restocking?"}, headers=headers).json()
    assert restock["rows"][0]["name"] == "Bread"

    csv_report = client.get(f"/api/reports/daily?day={as_of}&format=csv", headers=headers)
    assert csv_report.status_code == 200
    assert "150.00" in csv_report.text or "500.00" in csv_report.text
    pdf_report = client.get(f"/api/reports/monthly?format=pdf", headers=headers)
    assert pdf_report.status_code == 200
    assert pdf_report.content.startswith(b"%PDF")


def test_invalid_sale_and_search(client):
    headers, _ = register(client)
    as_of = client.get("/api/dashboard/summary", headers=headers).json()["as_of"]
    missing = client.post("/api/transactions", json={"type": "sale", "occurred_on": as_of, "items": []}, headers=headers)
    assert missing.status_code == 400
    bad_money = client.post(
        "/api/transactions",
        json={"type": "expense", "occurred_on": as_of, "description": "Tea", "amount_paisa": 0},
        headers=headers,
    )
    assert bad_money.status_code == 422
    product = add_product(client, headers, name="Tea", stock_millis=3000, low_stock_millis=3000)
    client.post(
        "/api/transactions",
        json={
            "type": "expense",
            "occurred_on": as_of,
            "description": "Staff chai",
            "amount_paisa": 15000,
        },
        headers=headers,
    )
    found = client.get("/api/transactions?q=chai", headers=headers)
    assert found.json()["total"] == 1
    assert client.get("/api/products?low_stock=true", headers=headers).json()["total"] >= 1
    deleted = client.delete(f"/api/products/{product['id']}", headers=headers)
    assert deleted.status_code == 200


def test_forged_token_is_rejected(client):
    register(client)
    forged = jwt.encode({"sub": "1"}, "not-the-test-secret", algorithm="HS256")
    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {forged}"})
    assert response.status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-jwt"}).status_code == 401


def test_cross_shop_cannot_touch_transactions_or_ledgers(client):
    headers_a, _ = register(client, email="ledger-a@example.com", shop="Ledger A")
    headers_b, _ = register(client, email="ledger-b@example.com", shop="Ledger B")
    as_of = client.get("/api/dashboard/summary", headers=headers_a).json()["as_of"]
    product = add_product(client, headers_a, stock_millis=5000)
    customer = client.post("/api/customers", json={"name": "Ali", "phone": "03001112233"}, headers=headers_a).json()
    created = client.post(
        "/api/transactions",
        json={
            "type": "credit",
            "customer_id": customer["id"],
            "occurred_on": as_of,
            "description": "Cash udhaar",
            "amount_paisa": 200000,
        },
        headers=headers_a,
    )
    assert created.status_code == 201, created.text
    transaction_id = created.json()["id"]

    assert client.get(f"/api/transactions/{transaction_id}", headers=headers_b).status_code == 404
    assert client.get(f"/api/customers/{customer['id']}/ledger", headers=headers_b).status_code == 404
    patched = client.patch(
        f"/api/transactions/{transaction_id}",
        json={"type": "expense", "occurred_on": as_of, "description": "rewrite", "amount_paisa": 100},
        headers=headers_b,
    )
    assert patched.status_code == 404
    assert client.delete(f"/api/transactions/{transaction_id}", headers=headers_b).status_code == 404
    other = client.get(f"/api/reports/daily?day={as_of}", headers=headers_b).json()
    assert other["outstanding_paisa"] == 0
    assert other["sales_paisa"] == 0
    assert client.get("/api/transactions", headers=headers_b).json()["total"] == 0
    assert client.get(f"/api/products/{product['id']}", headers=headers_b).status_code == 404


def test_partial_repayment_and_credit_reversal(client):
    headers, _ = register(client, email="repay@example.com")
    as_of = client.get("/api/dashboard/summary", headers=headers).json()["as_of"]
    customer = client.post("/api/customers", json={"name": "Ali", "phone": "03001112233"}, headers=headers).json()
    credit = client.post(
        "/api/transactions",
        json={
            "type": "credit",
            "customer_id": customer["id"],
            "occurred_on": as_of,
            "description": "Udhaar",
            "amount_paisa": 200000,
        },
        headers=headers,
    )
    assert credit.status_code == 201, credit.text
    partial = client.post(
        "/api/transactions",
        json={
            "type": "repayment",
            "customer_id": customer["id"],
            "occurred_on": as_of,
            "description": "Partial",
            "amount_paisa": 50000,
        },
        headers=headers,
    )
    assert partial.status_code == 201, partial.text
    ledger = client.get(f"/api/customers/{customer['id']}/ledger", headers=headers).json()
    assert ledger["outstanding_paisa"] == 150000

    over = client.post(
        "/api/transactions",
        json={
            "type": "repayment",
            "customer_id": customer["id"],
            "occurred_on": as_of,
            "description": "Too much",
            "amount_paisa": 150001,
        },
        headers=headers,
    )
    assert over.status_code == 400
    assert client.get(f"/api/customers/{customer['id']}/ledger", headers=headers).json()["outstanding_paisa"] == 150000

    void_repay = client.delete(f"/api/transactions/{partial.json()['id']}", headers=headers)
    assert void_repay.status_code == 200
    assert client.get(f"/api/customers/{customer['id']}/ledger", headers=headers).json()["outstanding_paisa"] == 200000

    void_credit = client.delete(f"/api/transactions/{credit.json()['id']}", headers=headers)
    assert void_credit.status_code == 200
    assert void_credit.json()["status"] == "void"
    cleared = client.get(f"/api/customers/{customer['id']}/ledger", headers=headers).json()
    assert cleared["outstanding_paisa"] == 0


def test_edit_cannot_drive_stock_negative(client):
    headers, _ = register(client, email="stock@example.com")
    as_of = client.get("/api/dashboard/summary", headers=headers).json()["as_of"]
    product = add_product(client, headers, stock_millis=5000, purchase_price_paisa=10000)
    created = client.post(
        "/api/transactions",
        json={
            "type": "sale",
            "occurred_on": as_of,
            "items": [
                {"product_id": product["id"], "product_name": "Cheeni", "unit": "kg", "quantity_millis": 2000, "line_total_paisa": 30000}
            ],
        },
        headers=headers,
    )
    assert created.status_code == 201, created.text
    too_big = client.patch(
        f"/api/transactions/{created.json()['id']}",
        json={
            "type": "sale",
            "occurred_on": as_of,
            "items": [
                {"product_id": product["id"], "product_name": "Cheeni", "unit": "kg", "quantity_millis": 9000, "line_total_paisa": 90000}
            ],
        },
        headers=headers,
    )
    assert too_big.status_code == 400
    assert client.get(f"/api/products/{product['id']}", headers=headers).json()["stock_millis"] == 3000
    assert client.get(f"/api/transactions/{created.json()['id']}", headers=headers).json()["total_paisa"] == 30000
