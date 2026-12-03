from tests.conftest import add_product, register


def _day(client, headers) -> str:
    response = client.get("/api/dashboard/summary", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["as_of"]


def _post(client, headers, day: str, kind: str, items: list[dict], description: str = "") -> dict:
    response = client.post(
        "/api/transactions",
        json={"type": kind, "occurred_on": day, "description": description, "items": items},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def _line(product: dict, quantity_millis: int, line_total_paisa: int) -> dict:
    return {
        "product_id": product["id"],
        "product_name": product["name"],
        "unit": product["unit"],
        "quantity_millis": quantity_millis,
        "line_total_paisa": line_total_paisa,
    }


def _report(client, headers, day: str) -> dict:
    response = client.get(f"/api/reports/daily?day={day}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def _product(client, headers, product_id: int) -> dict:
    response = client.get(f"/api/products/{product_id}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_two_purchases_keep_each_cost_on_the_remaining_stock(client):
    headers, _ = register(client, email="layers@example.com")
    day = _day(client, headers)
    product = add_product(client, headers, name="Cheeni", unit="kg", stock_millis=0, purchase_price_paisa=0)
    opening = _report(client, headers, day)["inventory_valuation_paisa"]
    assert opening == 0

    _post(client, headers, day, "purchase", [_line(product, 10000, 100000)], "First lot")
    _post(client, headers, day, "purchase", [_line(product, 10000, 300000)], "Second lot")

    report = _report(client, headers, day)
    assert _product(client, headers, product["id"])["stock_millis"] == 20000
    # The catalog still shows the latest truncated unit price. Valuation must not use it.
    assert _product(client, headers, product["id"])["purchase_price_paisa"] == 30000
    assert report["inventory_valuation_paisa"] == 400000
    assert report["purchases_paisa"] == 400000
    assert opening + report["purchases_paisa"] - report["cogs_paisa"] == report["inventory_valuation_paisa"]

    other, _ = register(client, email="layers-other@example.com", shop="Other Store")
    assert _report(client, other, day)["inventory_valuation_paisa"] == 0


def test_partial_then_complete_sale_reconciles_average_cost(client):
    headers, _ = register(client, email="average-sale@example.com")
    day = _day(client, headers)
    product = add_product(client, headers, name="Cheeni", unit="kg", stock_millis=0, purchase_price_paisa=0)
    _post(client, headers, day, "purchase", [_line(product, 10000, 100000)])
    _post(client, headers, day, "purchase", [_line(product, 10000, 300000)])

    partial = _post(client, headers, day, "sale", [_line(product, 10000, 250000)], "Half the stock")
    assert partial["items"][0]["cost_paisa"] == 200000
    after_partial = _report(client, headers, day)
    assert after_partial["cogs_paisa"] == 200000
    assert after_partial["inventory_valuation_paisa"] == 200000
    assert after_partial["profit_paisa"] == 50000
    assert 0 + after_partial["purchases_paisa"] - after_partial["cogs_paisa"] == after_partial["inventory_valuation_paisa"]

    final = _post(client, headers, day, "sale", [_line(product, 10000, 250000)], "Rest of the stock")
    assert final["items"][0]["cost_paisa"] == 200000
    closed = _report(client, headers, day)
    assert closed["cogs_paisa"] == 400000
    assert closed["inventory_valuation_paisa"] == 0
    assert _product(client, headers, product["id"])["stock_millis"] == 0
    assert 0 + closed["purchases_paisa"] - closed["cogs_paisa"] == closed["inventory_valuation_paisa"]


def test_three_units_for_100_paisa_keep_the_full_cost(client):
    headers, _ = register(client, email="paisa@example.com")
    day = _day(client, headers)
    product = add_product(client, headers, name="Matchbox", unit="piece", stock_millis=0, purchase_price_paisa=0)
    _post(client, headers, day, "purchase", [_line(product, 3000, 100)], "Three for one rupee")

    stored = _product(client, headers, product["id"])
    assert stored["purchase_price_paisa"] == 33
    assert stored["stock_millis"] == 3000
    before = _report(client, headers, day)
    assert before["inventory_valuation_paisa"] == 100
    assert before["purchases_paisa"] == 100
    assert before["cogs_paisa"] == 0

    sale = _post(client, headers, day, "sale", [_line(product, 3000, 100)], "Sold at cost")
    assert sale["items"][0]["cost_paisa"] == 100
    after = _report(client, headers, day)
    assert after["cogs_paisa"] == 100
    assert after["inventory_valuation_paisa"] == 0
    assert after["profit_paisa"] == 0
    assert 0 + after["purchases_paisa"] - after["cogs_paisa"] == after["inventory_valuation_paisa"]


def test_partial_sale_keeps_the_paisa_that_do_not_divide_evenly(client):
    headers, _ = register(client, email="remainder@example.com")
    day = _day(client, headers)
    product = add_product(client, headers, name="Matchbox", unit="piece", stock_millis=0, purchase_price_paisa=0)
    _post(client, headers, day, "purchase", [_line(product, 3000, 100)])

    first = _post(client, headers, day, "sale", [_line(product, 1000, 40)], "One unit")
    assert first["items"][0]["cost_paisa"] == 33
    mid = _report(client, headers, day)
    assert mid["inventory_valuation_paisa"] == 67
    assert mid["cogs_paisa"] == 33
    assert 0 + mid["purchases_paisa"] - mid["cogs_paisa"] == mid["inventory_valuation_paisa"]

    rest = _post(client, headers, day, "sale", [_line(product, 2000, 60)], "Remaining units")
    assert rest["items"][0]["cost_paisa"] == 67
    closed = _report(client, headers, day)
    assert closed["cogs_paisa"] == 100
    assert closed["inventory_valuation_paisa"] == 0
    assert closed["profit_paisa"] == 0
    assert 0 + closed["purchases_paisa"] - closed["cogs_paisa"] == closed["inventory_valuation_paisa"]


def test_purchase_edit_replaces_the_exact_lot_cost(client):
    headers, _ = register(client, email="purchase-edit@example.com")
    day = _day(client, headers)
    product = add_product(client, headers, name="Cheeni", unit="kg", stock_millis=0, purchase_price_paisa=0)
    purchase = _post(client, headers, day, "purchase", [_line(product, 10000, 100000)], "Booked short")
    assert _report(client, headers, day)["inventory_valuation_paisa"] == 100000

    edited = client.patch(
        f"/api/transactions/{purchase['id']}",
        json={
            "type": "purchase",
            "occurred_on": day,
            "description": "Corrected invoice",
            "items": [_line(product, 10000, 250000)],
        },
        headers=headers,
    )
    assert edited.status_code == 200, edited.text
    report = _report(client, headers, day)
    assert report["inventory_valuation_paisa"] == 250000
    assert report["purchases_paisa"] == 250000
    assert _product(client, headers, product["id"])["stock_millis"] == 10000
    assert 0 + report["purchases_paisa"] - report["cogs_paisa"] == report["inventory_valuation_paisa"]


def test_purchase_void_removes_only_that_lot(client):
    headers, _ = register(client, email="purchase-void@example.com")
    day = _day(client, headers)
    product = add_product(client, headers, name="Cheeni", unit="kg", stock_millis=0, purchase_price_paisa=0)
    _post(client, headers, day, "purchase", [_line(product, 10000, 100000)], "Keep")
    second = _post(client, headers, day, "purchase", [_line(product, 10000, 300000)], "Void this")

    voided = client.delete(f"/api/transactions/{second['id']}", headers=headers)
    assert voided.status_code == 200, voided.text
    assert voided.json()["status"] == "void"
    report = _report(client, headers, day)
    assert _product(client, headers, product["id"])["stock_millis"] == 10000
    assert report["inventory_valuation_paisa"] == 100000
    assert report["purchases_paisa"] == 100000
    assert 0 + report["purchases_paisa"] - report["cogs_paisa"] == report["inventory_valuation_paisa"]


def test_void_purchase_after_its_stock_was_sold_is_rejected(client):
    headers, _ = register(client, email="purchase-consumed@example.com")
    day = _day(client, headers)
    product = add_product(client, headers, name="Matchbox", unit="piece", stock_millis=0, purchase_price_paisa=0)
    purchase = _post(client, headers, day, "purchase", [_line(product, 3000, 100)])
    _post(client, headers, day, "sale", [_line(product, 3000, 100)], "Sold at cost")

    rejected = client.delete(f"/api/transactions/{purchase['id']}", headers=headers)
    assert rejected.status_code == 400, rejected.text
    stored = _product(client, headers, product["id"])
    report = _report(client, headers, day)
    assert stored["stock_millis"] == 0
    assert report["inventory_valuation_paisa"] == 0
    assert report["cogs_paisa"] == 100
    assert report["purchases_paisa"] == 100
    assert report["profit_paisa"] == 0


def test_sale_edit_keeps_historical_cost_after_a_later_purchase(client):
    headers, _ = register(client, email="sale-after-purchase@example.com")
    day = _day(client, headers)
    product = add_product(client, headers, name="Cheeni", unit="kg", stock_millis=0, purchase_price_paisa=0)
    _post(client, headers, day, "purchase", [_line(product, 10000, 100000)], "Cheap lot")
    sale = _post(client, headers, day, "sale", [_line(product, 1000, 15000)], "One kilo")
    assert sale["items"][0]["cost_paisa"] == 10000
    _post(client, headers, day, "purchase", [_line(product, 10000, 300000)], "Dear lot")

    same_quantity = client.patch(
        f"/api/transactions/{sale['id']}",
        json={
            "type": "sale",
            "occurred_on": day,
            "description": "Note only",
            "items": [_line(product, 1000, 15000)],
        },
        headers=headers,
    )
    assert same_quantity.status_code == 200, same_quantity.text
    assert same_quantity.json()["items"][0]["cost_paisa"] == 10000
    held = _report(client, headers, day)
    assert held["cogs_paisa"] == 10000
    assert held["inventory_valuation_paisa"] == 390000
    assert 0 + held["purchases_paisa"] - held["cogs_paisa"] == held["inventory_valuation_paisa"]

    larger = client.patch(
        f"/api/transactions/{sale['id']}",
        json={
            "type": "sale",
            "occurred_on": day,
            "description": "Two kilos",
            "items": [_line(product, 2000, 30000)],
        },
        headers=headers,
    )
    assert larger.status_code == 200, larger.text
    assert larger.json()["items"][0]["cost_paisa"] == 20000
    grown = _report(client, headers, day)
    assert grown["cogs_paisa"] == 20000
    assert grown["inventory_valuation_paisa"] == 380000
    assert _product(client, headers, product["id"])["stock_millis"] == 18000
    assert 0 + grown["purchases_paisa"] - grown["cogs_paisa"] == grown["inventory_valuation_paisa"]


def test_negative_stock_is_still_rejected(client):
    headers, _ = register(client, email="negative-stock@example.com")
    day = _day(client, headers)
    product = add_product(client, headers, name="Cheeni", unit="kg", stock_millis=1000, purchase_price_paisa=10000)
    before = _report(client, headers, day)["inventory_valuation_paisa"]
    assert before == 10000

    rejected = client.post(
        "/api/transactions",
        json={
            "type": "sale",
            "occurred_on": day,
            "description": "Too much",
            "items": [_line(product, 2000, 30000)],
        },
        headers=headers,
    )
    assert rejected.status_code == 400, rejected.text
    assert _product(client, headers, product["id"])["stock_millis"] == 1000
    report = _report(client, headers, day)
    assert report["inventory_valuation_paisa"] == before
    assert report["cogs_paisa"] == 0
    assert report["sales_paisa"] == 0
