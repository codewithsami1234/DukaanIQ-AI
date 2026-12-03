from datetime import date, timedelta

from tests.conftest import add_product, register


def _day(client, headers) -> date:
    response = client.get("/api/dashboard/summary", headers=headers)
    assert response.status_code == 200, response.text
    return date.fromisoformat(response.json()["as_of"])


def _report(client, headers, day: date) -> dict:
    response = client.get(f"/api/reports/daily?day={day.isoformat()}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def _post(client, headers, day: date, kind: str, **extra) -> dict:
    body = {"type": kind, "occurred_on": day.isoformat(), "description": kind}
    body.update(extra)
    response = client.post("/api/transactions", json=body, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_later_activity_does_not_change_an_earlier_day(client):
    headers, _ = register(client, email="history@example.com")
    today = _day(client, headers)
    yesterday = today - timedelta(days=1)
    product = add_product(client, headers, name="Cheeni", unit="kg", stock_millis=0, purchase_price_paisa=0)
    customer = client.post("/api/customers", json={"name": "Ali", "phone": "03001112233"}, headers=headers).json()
    line = {
        "product_id": product["id"],
        "product_name": "Cheeni",
        "unit": "kg",
        "quantity_millis": 10000,
        "line_total_paisa": 100000,
    }
    _post(client, headers, yesterday, "purchase", items=[line])
    before = _report(client, headers, yesterday)
    assert before["purchases_paisa"] == 100000
    assert before["sales_paisa"] == 0
    assert before["cogs_paisa"] == 0
    assert before["inventory_valuation_paisa"] == 100000
    assert before["outstanding_paisa"] == 0

    sale = _post(
        client,
        headers,
        yesterday,
        "sale",
        items=[{**line, "quantity_millis": 4000, "line_total_paisa": 60000}],
    )
    assert sale["items"][0]["cost_paisa"] == 40000
    credit = _post(
        client,
        headers,
        yesterday,
        "credit",
        customer_id=customer["id"],
        amount_paisa=200000,
        items=[],
    )
    held = _report(client, headers, yesterday)
    assert held["sales_paisa"] == 60000
    assert held["cogs_paisa"] == 40000
    assert held["inventory_valuation_paisa"] == 60000
    assert held["outstanding_paisa"] == 200000

    _post(client, headers, today, "repayment", customer_id=customer["id"], amount_paisa=50000, items=[])
    _post(
        client,
        headers,
        today,
        "sale",
        items=[{**line, "quantity_millis": 1000, "line_total_paisa": 15000}],
    )
    patched = client.patch(f"/api/products/{product['id']}", json={"purchase_price_paisa": 50000}, headers=headers)
    assert patched.status_code == 200, patched.text
    earlier = _report(client, headers, yesterday)
    assert earlier["sales_paisa"] == 60000
    assert earlier["cogs_paisa"] == 40000
    assert earlier["inventory_valuation_paisa"] == 60000
    assert earlier["outstanding_paisa"] == 200000
    assert earlier["purchases_paisa"] == 100000

    current = _report(client, headers, today)
    assert current["sales_paisa"] == 15000
    assert current["outstanding_paisa"] == 150000
    dashboard = client.get(f"/api/dashboard/summary?as_of={yesterday.isoformat()}", headers=headers).json()
    assert dashboard["sales_paisa"] == 60000
    assert dashboard["outstanding_paisa"] == 200000

    voided = client.delete(f"/api/transactions/{sale['id']}", headers=headers)
    assert voided.status_code == 200, voided.text
    after_void = _report(client, headers, yesterday)
    assert after_void["sales_paisa"] == 60000
    assert after_void["cogs_paisa"] == 40000
    assert after_void["inventory_valuation_paisa"] == 60000
    untouched = client.get(f"/api/transactions/{credit['id']}", headers=headers).json()
    assert untouched["status"] == "confirmed"
    assert untouched["total_paisa"] == 200000


def test_edit_on_a_later_day_keeps_the_original_day_and_shows_the_correction_afterward(client):
    headers, _ = register(client, email="edit-history@example.com")
    today = _day(client, headers)
    yesterday = today - timedelta(days=1)
    before = yesterday - timedelta(days=1)
    product = add_product(client, headers, name="Cheeni", unit="kg", stock_millis=0, purchase_price_paisa=0)
    customer = client.post("/api/customers", json={"name": "Ali", "phone": "03001112233"}, headers=headers).json()
    purchase = {
        "product_id": product["id"],
        "product_name": "Cheeni",
        "unit": "kg",
        "quantity_millis": 10000,
        "line_total_paisa": 100000,
    }
    _post(client, headers, yesterday, "purchase", items=[purchase])
    sale = _post(
        client,
        headers,
        yesterday,
        "sale",
        items=[{**purchase, "quantity_millis": 4000, "line_total_paisa": 60000}],
    )
    assert sale["items"][0]["cost_paisa"] == 40000
    credit = _post(client, headers, yesterday, "credit", customer_id=customer["id"], amount_paisa=200000, items=[])

    original = _report(client, headers, yesterday)
    assert original["purchases_paisa"] == 100000
    assert original["sales_paisa"] == 60000
    assert original["cogs_paisa"] == 40000
    assert original["inventory_valuation_paisa"] == 60000
    assert original["outstanding_paisa"] == 200000
    assert _report(client, headers, before)["inventory_valuation_paisa"] == 0
    assert _report(client, headers, before)["outstanding_paisa"] == 0

    edited_sale = client.patch(
        f"/api/transactions/{sale['id']}",
        json={
            "type": "sale",
            "occurred_on": yesterday.isoformat(),
            "description": "Corrected sale",
            "items": [{**purchase, "quantity_millis": 2000, "line_total_paisa": 30000}],
        },
        headers=headers,
    )
    assert edited_sale.status_code == 200, edited_sale.text
    assert edited_sale.json()["items"][0]["cost_paisa"] == 20000
    edited_credit = client.patch(
        f"/api/transactions/{credit['id']}",
        json={
            "type": "credit",
            "customer_id": customer["id"],
            "occurred_on": yesterday.isoformat(),
            "description": "Corrected udhaar",
            "amount_paisa": 120000,
        },
        headers=headers,
    )
    assert edited_credit.status_code == 200, edited_credit.text

    earlier = _report(client, headers, yesterday)
    assert earlier["purchases_paisa"] == 100000
    assert earlier["sales_paisa"] == 60000
    assert earlier["cogs_paisa"] == 40000
    assert earlier["inventory_valuation_paisa"] == 60000
    assert earlier["outstanding_paisa"] == 200000
    assert _report(client, headers, before)["sales_paisa"] == 0
    assert _report(client, headers, before)["outstanding_paisa"] == 0

    current = _report(client, headers, today)
    assert current["sales_paisa"] == 0
    assert current["cogs_paisa"] == 0
    assert current["inventory_valuation_paisa"] == 80000
    assert current["outstanding_paisa"] == 120000
    span = client.get(f"/api/reports/weekly?day={today.isoformat()}", headers=headers)
    assert span.status_code == 200, span.text
    books = span.json()
    assert books["sales_paisa"] == 30000
    assert books["cogs_paisa"] == 20000
    assert books["purchases_paisa"] == 100000
    assert books["inventory_valuation_paisa"] == 80000
    assert books["outstanding_paisa"] == 120000
    assert books["purchases_paisa"] - books["cogs_paisa"] == books["inventory_valuation_paisa"]
    saved = client.get(f"/api/transactions/{sale['id']}", headers=headers).json()
    assert saved["total_paisa"] == 30000
    assert saved["items"][0]["quantity_millis"] == 2000
    assert saved["items"][0]["cost_paisa"] == 20000
    stock = client.get(f"/api/products/{product['id']}", headers=headers).json()
    assert stock["stock_millis"] == 8000
