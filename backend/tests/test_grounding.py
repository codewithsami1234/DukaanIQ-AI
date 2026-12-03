from tests.conftest import add_product, register


def test_grounded_draft_confirms_and_invented_values_do_not(client):
    headers, _ = register(client, email="ground@example.com")
    product = add_product(client, headers, name="Cheeni", unit="kg", stock_millis=10000, purchase_price_paisa=10000)
    other = add_product(client, headers, name="Oil", unit="bottle", stock_millis=1000, purchase_price_paisa=10000)
    customer = client.post("/api/customers", json={"name": "Ali", "phone": "03001112233"}, headers=headers).json()
    text = "Ali ne 2 kilo cheeni 500 rupay udhaar liye"
    parsed = client.post("/api/ai/parse", json={"text": text}, headers=headers)
    assert parsed.status_code == 200, parsed.text
    body = parsed.json()
    draft = body["draft"]
    assert draft["recognized"] is True
    assert draft["customer_id"] == customer["id"]
    assert draft["items"][0]["product_id"] == product["id"]
    assert draft["items"][0]["quantity_millis"] == 2000
    assert draft["items"][0]["line_total_paisa"] == 50000
    assert body["suggestion_id"] is not None

    confirmed = client.post(
        "/api/transactions",
        json={
            "type": "credit",
            "customer_id": customer["id"],
            "occurred_on": draft["occurred_on"],
            "description": draft["description"],
            "suggestion_id": body["suggestion_id"],
            "items": [
                {
                    "product_id": product["id"],
                    "product_name": "Cheeni",
                    "unit": "kg",
                    "quantity_millis": 2000,
                    "line_total_paisa": 50000,
                }
            ],
        },
        headers=headers,
    )
    assert confirmed.status_code == 201, confirmed.text
    assert confirmed.json()["total_paisa"] == 50000

    parsed_again = client.post("/api/ai/parse", json={"text": text}, headers=headers).json()
    invented = client.post(
        "/api/transactions",
        json={
            "type": "credit",
            "customer_id": customer["id"],
            "occurred_on": parsed_again["draft"]["occurred_on"],
            "description": "changed",
            "suggestion_id": parsed_again["suggestion_id"],
            "items": [
                {
                    "product_id": product["id"],
                    "product_name": "Cheeni",
                    "unit": "kg",
                    "quantity_millis": 2000,
                    "line_total_paisa": 99999,
                }
            ],
        },
        headers=headers,
    )
    assert invented.status_code == 400
    swapped = client.post(
        "/api/transactions",
        json={
            "type": "credit",
            "customer_id": customer["id"],
            "occurred_on": parsed_again["draft"]["occurred_on"],
            "description": "changed",
            "suggestion_id": parsed_again["suggestion_id"],
            "items": [
                {
                    "product_id": other["id"],
                    "product_name": "Oil",
                    "unit": "bottle",
                    "quantity_millis": 2000,
                    "line_total_paisa": 50000,
                }
            ],
        },
        headers=headers,
    )
    assert swapped.status_code == 400
    assert client.get("/api/transactions", headers=headers).json()["total"] == 1


def test_unknown_product_customer_and_ambiguous_text_are_not_saved(client):
    headers, _ = register(client, email="ground-no@example.com")
    missing_product = client.post("/api/ai/parse", json={"text": "Aaj 2 kilo mystery 100 rupay ki biki"}, headers=headers).json()
    assert missing_product["draft"]["recognized"] is False
    assert missing_product["suggestion_id"] is None

    missing_customer = client.post("/api/ai/parse", json={"text": "Ali ne 500 rupay udhaar liye"}, headers=headers).json()
    assert missing_customer["draft"]["recognized"] is False
    assert missing_customer["draft"]["customer_name"] == "Ali"
    assert missing_customer["suggestion_id"] is None

    ambiguous = client.post(
        "/api/ai/parse",
        json={"text": "Ali ne 500 ka saman liya aur Ahmed ne 700 ka saman liya"},
        headers=headers,
    ).json()
    assert ambiguous["draft"]["recognized"] is False
    assert ambiguous["draft"]["customer_name"] is None
    assert ambiguous["suggestion_id"] is None
    assert client.get("/api/transactions", headers=headers).json()["total"] == 0
