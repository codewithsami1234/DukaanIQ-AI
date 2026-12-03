from tests.conftest import add_product, register


def _day(client, headers) -> str:
    response = client.get("/api/dashboard/summary", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["as_of"]


def _sale(client, headers, day: str, items: list[dict], description: str = "Counter sale") -> dict:
    response = client.post(
        "/api/transactions",
        json={"type": "sale", "occurred_on": day, "description": description, "items": items},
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


def _patch_sale(client, headers, sale: dict, day: str, items: list[dict], description: str) -> object:
    return client.patch(
        f"/api/transactions/{sale['id']}",
        json={"type": "sale", "occurred_on": day, "description": description, "items": items},
        headers=headers,
    )


def _reload(client, headers, transaction_id: int) -> dict:
    response = client.get(f"/api/transactions/{transaction_id}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def _costs(tx: dict) -> dict[int, int]:
    return {item["product_id"]: item["cost_paisa"] for item in tx["items"]}


def _set_price(client, headers, product_id: int, purchase_price_paisa: int) -> None:
    response = client.patch(f"/api/products/{product_id}", json={"purchase_price_paisa": purchase_price_paisa}, headers=headers)
    assert response.status_code == 200, response.text


def _stock(client, headers, product_id: int) -> int:
    response = client.get(f"/api/products/{product_id}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["stock_millis"]


def test_purchase_price_change_does_not_rewrite_sale_cost(client):
    headers, _ = register(client, email="cost-price@example.com")
    day = _day(client, headers)
    product = add_product(client, headers, name="Cheeni", unit="kg", stock_millis=10000, purchase_price_paisa=10000)
    untouched = _sale(client, headers, day, [_line(product, 1000, 15000)], "Kept aside")
    edited = _sale(client, headers, day, [_line(product, 1000, 15000)], "Original")
    assert edited["items"][0]["cost_paisa"] == 10000
    assert untouched["items"][0]["cost_paisa"] == 10000
    _set_price(client, headers, product["id"], 50000)

    response = _patch_sale(client, headers, edited, day, [_line(product, 1000, 15000)], "Original")
    assert response.status_code == 200, response.text
    assert response.json()["items"][0]["cost_paisa"] == 10000
    assert _costs(_reload(client, headers, untouched["id"])) == {product["id"]: 10000}
    report = client.get(f"/api/reports/daily?day={day}", headers=headers)
    assert report.status_code == 200, report.text
    assert report.json()["cogs_paisa"] == 20000


def test_description_edit_keeps_historical_cost(client):
    headers, _ = register(client, email="cost-note@example.com")
    day = _day(client, headers)
    product = add_product(client, headers, name="Cheeni", unit="kg", stock_millis=5000, purchase_price_paisa=10000)
    sale = _sale(client, headers, day, [_line(product, 1000, 15000)])
    _set_price(client, headers, product["id"], 50000)

    response = _patch_sale(client, headers, sale, day, [_line(product, 1000, 15000)], "Corrected note")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["description"] == "Corrected note"
    assert body["items"][0]["cost_paisa"] == 10000
    assert body["total_paisa"] == 15000
    assert _stock(client, headers, product["id"]) == 4000


def test_quantity_edit_keeps_historical_unit_cost(client):
    headers, _ = register(client, email="cost-qty@example.com")
    day = _day(client, headers)
    product = add_product(client, headers, name="Cheeni", unit="kg", stock_millis=10000, purchase_price_paisa=10000)
    sale = _sale(client, headers, day, [_line(product, 1000, 15000)])
    assert sale["items"][0]["cost_paisa"] == 10000
    _set_price(client, headers, product["id"], 50000)

    response = _patch_sale(client, headers, sale, day, [_line(product, 2000, 30000)], "Two kilos")
    assert response.status_code == 200, response.text
    assert response.json()["items"][0]["cost_paisa"] == 20000
    assert response.json()["items"][0]["quantity_millis"] == 2000
    assert _stock(client, headers, product["id"]) == 8000


def test_each_sale_line_keeps_its_own_cost(client):
    headers, _ = register(client, email="cost-lines@example.com")
    day = _day(client, headers)
    cheeni = add_product(client, headers, name="Cheeni", unit="kg", stock_millis=10000, purchase_price_paisa=10000)
    oil = add_product(client, headers, name="Oil", unit="bottle", stock_millis=10000, purchase_price_paisa=20000)
    sale = _sale(
        client,
        headers,
        day,
        [_line(cheeni, 1000, 15000), _line(oil, 2000, 8000)],
    )
    assert _costs(sale) == {cheeni["id"]: 10000, oil["id"]: 40000}
    _set_price(client, headers, cheeni["id"], 50000)
    _set_price(client, headers, oil["id"], 90000)

    response = _patch_sale(
        client,
        headers,
        sale,
        day,
        [_line(cheeni, 1000, 15000), _line(oil, 2000, 8000)],
        "Both lines",
    )
    assert response.status_code == 200, response.text
    assert _costs(response.json()) == {cheeni["id"]: 10000, oil["id"]: 40000}


def test_new_line_uses_the_current_purchase_price(client):
    headers, _ = register(client, email="cost-new@example.com")
    day = _day(client, headers)
    cheeni = add_product(client, headers, name="Cheeni", unit="kg", stock_millis=10000, purchase_price_paisa=10000)
    oil = add_product(client, headers, name="Oil", unit="bottle", stock_millis=5000, purchase_price_paisa=30000)
    sale = _sale(client, headers, day, [_line(cheeni, 1000, 15000)])
    _set_price(client, headers, cheeni["id"], 50000)

    fresh = _sale(client, headers, day, [_line(cheeni, 1000, 15000)], "After the price change")
    assert fresh["items"][0]["cost_paisa"] == 50000

    response = _patch_sale(
        client,
        headers,
        sale,
        day,
        [_line(cheeni, 1000, 15000), _line(oil, 1000, 4000)],
        "Added oil",
    )
    assert response.status_code == 200, response.text
    assert _costs(response.json()) == {cheeni["id"]: 10000, oil["id"]: 30000}
    assert _stock(client, headers, oil["id"]) == 4000


def test_removed_line_restores_stock_and_leaves_the_other_cost(client):
    headers, _ = register(client, email="cost-remove@example.com")
    day = _day(client, headers)
    cheeni = add_product(client, headers, name="Cheeni", unit="kg", stock_millis=10000, purchase_price_paisa=10000)
    oil = add_product(client, headers, name="Oil", unit="bottle", stock_millis=8000, purchase_price_paisa=20000)
    other = _sale(client, headers, day, [_line(oil, 1000, 4000)], "Separate oil sale")
    sale = _sale(client, headers, day, [_line(cheeni, 1000, 15000), _line(oil, 2000, 8000)])
    _set_price(client, headers, cheeni["id"], 50000)
    _set_price(client, headers, oil["id"], 90000)

    response = _patch_sale(client, headers, sale, day, [_line(cheeni, 1000, 15000)], "Oil removed")
    assert response.status_code == 200, response.text
    assert _costs(response.json()) == {cheeni["id"]: 10000}
    assert _stock(client, headers, cheeni["id"]) == 9000
    assert _stock(client, headers, oil["id"]) == 7000
    assert _costs(_reload(client, headers, other["id"])) == {oil["id"]: 20000}
    report = client.get(f"/api/reports/daily?day={day}", headers=headers).json()
    assert report["cogs_paisa"] == 30000


def test_unrelated_product_price_does_not_change_sale_cost(client):
    headers, _ = register(client, email="cost-other@example.com")
    day = _day(client, headers)
    cheeni = add_product(client, headers, name="Cheeni", unit="kg", stock_millis=5000, purchase_price_paisa=10000)
    rice = add_product(client, headers, name="Rice", unit="kg", stock_millis=5000, purchase_price_paisa=10000)
    sale = _sale(client, headers, day, [_line(cheeni, 1000, 15000)])
    _set_price(client, headers, rice["id"], 99000)

    response = _patch_sale(client, headers, sale, day, [_line(cheeni, 1000, 15000)], "Note only")
    assert response.status_code == 200, response.text
    assert response.json()["items"][0]["cost_paisa"] == 10000
    assert _stock(client, headers, rice["id"]) == 5000
    assert client.get(f"/api/products/{rice['id']}", headers=headers).json()["purchase_price_paisa"] == 99000


def test_failed_edit_leaves_the_sale_and_stock_unchanged(client):
    headers, _ = register(client, email="cost-fail@example.com")
    day = _day(client, headers)
    product = add_product(client, headers, name="Cheeni", unit="kg", stock_millis=1000, purchase_price_paisa=10000)
    sale = _sale(client, headers, day, [_line(product, 1000, 15000)], "All the stock")
    assert _stock(client, headers, product["id"]) == 0
    _set_price(client, headers, product["id"], 50000)

    rejected = _patch_sale(client, headers, sale, day, [_line(product, 2000, 30000)], "Too much")
    assert rejected.status_code == 400
    saved = _reload(client, headers, sale["id"])
    assert saved["description"] == "All the stock"
    assert saved["total_paisa"] == 15000
    assert saved["status"] == "confirmed"
    assert _costs(saved) == {product["id"]: 10000}
    assert saved["items"][0]["quantity_millis"] == 1000
    assert _stock(client, headers, product["id"]) == 0


def test_three_line_edit_reloads_every_saved_line(client):
    headers, _ = register(client, email="cost-three@example.com")
    day = _day(client, headers)
    cheeni = add_product(client, headers, name="Cheeni", unit="kg", stock_millis=10000, purchase_price_paisa=10000)
    oil = add_product(client, headers, name="Oil", unit="bottle", stock_millis=10000, purchase_price_paisa=20000)
    rice = add_product(client, headers, name="Rice", unit="kg", stock_millis=10000, purchase_price_paisa=30000)
    sale = _sale(
        client,
        headers,
        day,
        [_line(cheeni, 1000, 15000), _line(oil, 2000, 8000), _line(rice, 1000, 4000)],
        "Three lines",
    )
    assert [(item["product_id"], item["quantity_millis"], item["line_total_paisa"]) for item in sale["items"]] == [
        (cheeni["id"], 1000, 15000),
        (oil["id"], 2000, 8000),
        (rice["id"], 1000, 4000),
    ]

    response = _patch_sale(
        client,
        headers,
        sale,
        day,
        [_line(cheeni, 2000, 30000), _line(oil, 2000, 8000), _line(rice, 1000, 4000)],
        "Cheeni doubled",
    )
    assert response.status_code == 200, response.text
    saved = _reload(client, headers, sale["id"])
    assert saved["description"] == "Cheeni doubled"
    assert [(item["product_id"], item["quantity_millis"], item["line_total_paisa"]) for item in saved["items"]] == [
        (cheeni["id"], 2000, 30000),
        (oil["id"], 2000, 8000),
        (rice["id"], 1000, 4000),
    ]
    assert _costs(saved) == {cheeni["id"]: 20000, oil["id"]: 40000, rice["id"]: 30000}
    assert len(saved["items"]) == 3


def test_duplicate_product_lines_are_not_paired_by_guessing(client):
    headers, _ = register(client, email="cost-ambiguous@example.com")
    day = _day(client, headers)
    product = add_product(client, headers, name="Cheeni", unit="kg", stock_millis=10000, purchase_price_paisa=10000)
    sale = _sale(client, headers, day, [_line(product, 1000, 15000)])
    _set_price(client, headers, product["id"], 50000)

    rejected = _patch_sale(
        client,
        headers,
        sale,
        day,
        [_line(product, 1000, 15000), _line(product, 1000, 15000)],
        "Two of the same",
    )
    assert rejected.status_code == 400
    saved = _reload(client, headers, sale["id"])
    assert saved["description"] == "Counter sale"
    assert len(saved["items"]) == 1
    assert _costs(saved) == {product["id"]: 10000}
    assert _stock(client, headers, product["id"]) == 9000
