from tests.conftest import register


def _customer(client, headers, name="Ali"):
    response = client.post("/api/customers", json={"name": name, "phone": "03001112233"}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def _as_of(client, headers) -> str:
    response = client.get("/api/dashboard/summary", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["as_of"]


def _post(client, headers, body: dict) -> dict:
    response = client.post("/api/transactions", json=body, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def _credit(client, headers, customer_id: int, day: str, amount: int, description: str = "Udhaar") -> dict:
    return _post(
        client,
        headers,
        {
            "type": "credit",
            "customer_id": customer_id,
            "occurred_on": day,
            "description": description,
            "amount_paisa": amount,
        },
    )


def _repay(client, headers, customer_id: int, day: str, amount: int, description: str = "Repayment") -> dict:
    return _post(
        client,
        headers,
        {
            "type": "repayment",
            "customer_id": customer_id,
            "occurred_on": day,
            "description": description,
            "amount_paisa": amount,
        },
    )


def _ledger(client, headers, customer_id: int) -> dict:
    response = client.get(f"/api/customers/{customer_id}/ledger", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def _rows(ledger: dict) -> list[tuple]:
    return [
        (entry["id"], entry["transaction_id"], entry["direction"], entry["amount_paisa"], entry["voided"])
        for entry in ledger["entries"]
    ]


def _transaction(client, headers, transaction_id: int) -> dict:
    response = client.get(f"/api/transactions/{transaction_id}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_void_credit_after_partial_repayment_is_rejected(client):
    headers, _ = register(client, email="void-credit@example.com")
    day = _as_of(client, headers)
    customer = _customer(client, headers)
    credit = _credit(client, headers, customer["id"], day, 200000)
    repayment = _repay(client, headers, customer["id"], day, 50000, "Partial")
    before = _ledger(client, headers, customer["id"])
    assert before["outstanding_paisa"] == 150000

    rejected = client.delete(f"/api/transactions/{credit['id']}", headers=headers)
    assert rejected.status_code == 400
    assert "outstanding udhaar" in rejected.json()["detail"].lower()

    after = _ledger(client, headers, customer["id"])
    assert after["outstanding_paisa"] == 150000
    assert _rows(after) == _rows(before)
    saved = _transaction(client, headers, credit["id"])
    assert saved["status"] == "confirmed"
    assert saved["total_paisa"] == 200000
    assert saved["description"] == "Udhaar"
    assert _transaction(client, headers, repayment["id"])["status"] == "confirmed"
    assert _transaction(client, headers, repayment["id"])["total_paisa"] == 50000


def test_edit_credit_below_repayments_is_rejected(client):
    headers, _ = register(client, email="edit-credit@example.com")
    day = _as_of(client, headers)
    customer = _customer(client, headers, "Sara")
    credit = _credit(client, headers, customer["id"], day, 200000)
    repayment = _repay(client, headers, customer["id"], day, 150000)
    before = _ledger(client, headers, customer["id"])
    assert before["outstanding_paisa"] == 50000

    rejected = client.patch(
        f"/api/transactions/{credit['id']}",
        json={
            "type": "credit",
            "customer_id": customer["id"],
            "occurred_on": day,
            "description": "Reduced",
            "amount_paisa": 10000,
        },
        headers=headers,
    )
    assert rejected.status_code == 400
    assert "outstanding udhaar" in rejected.json()["detail"].lower()

    after = _ledger(client, headers, customer["id"])
    assert after["outstanding_paisa"] == 50000
    assert _rows(after) == _rows(before)
    saved = _transaction(client, headers, credit["id"])
    assert saved["status"] == "confirmed"
    assert saved["total_paisa"] == 200000
    assert saved["description"] == "Udhaar"
    assert _transaction(client, headers, repayment["id"])["total_paisa"] == 150000
    assert _transaction(client, headers, repayment["id"])["status"] == "confirmed"


def test_edit_credit_down_to_repayments_reaches_zero(client):
    headers, _ = register(client, email="edit-zero@example.com")
    day = _as_of(client, headers)
    customer = _customer(client, headers)
    credit = _credit(client, headers, customer["id"], day, 200000)
    repayment = _repay(client, headers, customer["id"], day, 150000)

    edited = client.patch(
        f"/api/transactions/{credit['id']}",
        json={
            "type": "credit",
            "customer_id": customer["id"],
            "occurred_on": day,
            "description": "Matches repayments",
            "amount_paisa": 150000,
        },
        headers=headers,
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["total_paisa"] == 150000
    ledger = _ledger(client, headers, customer["id"])
    assert ledger["outstanding_paisa"] == 0
    assert _transaction(client, headers, repayment["id"])["total_paisa"] == 150000
    assert _transaction(client, headers, repayment["id"])["status"] == "confirmed"


def test_edit_credit_above_repayments_keeps_the_remainder(client):
    headers, _ = register(client, email="edit-up@example.com")
    day = _as_of(client, headers)
    customer = _customer(client, headers)
    credit = _credit(client, headers, customer["id"], day, 200000)
    _repay(client, headers, customer["id"], day, 150000)

    edited = client.patch(
        f"/api/transactions/{credit['id']}",
        json={
            "type": "credit",
            "customer_id": customer["id"],
            "occurred_on": day,
            "description": "Still open",
            "amount_paisa": 180000,
        },
        headers=headers,
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["total_paisa"] == 180000
    assert _ledger(client, headers, customer["id"])["outstanding_paisa"] == 30000


def test_void_credit_with_no_repayment_still_clears_the_balance(client):
    headers, _ = register(client, email="void-open@example.com")
    day = _as_of(client, headers)
    customer = _customer(client, headers)
    credit = _credit(client, headers, customer["id"], day, 200000)
    assert _ledger(client, headers, customer["id"])["outstanding_paisa"] == 200000

    voided = client.delete(f"/api/transactions/{credit['id']}", headers=headers)
    assert voided.status_code == 200, voided.text
    assert voided.json()["status"] == "void"
    cleared = _ledger(client, headers, customer["id"])
    assert cleared["outstanding_paisa"] == 0
    assert cleared["entries"] == []


def test_partial_and_exact_repayments_still_follow_the_balance(client):
    headers, _ = register(client, email="repay-rules@example.com")
    day = _as_of(client, headers)
    customer = _customer(client, headers)
    _credit(client, headers, customer["id"], day, 200000)
    _repay(client, headers, customer["id"], day, 50000, "Partial")
    assert _ledger(client, headers, customer["id"])["outstanding_paisa"] == 150000

    too_much = client.post(
        "/api/transactions",
        json={
            "type": "repayment",
            "customer_id": customer["id"],
            "occurred_on": day,
            "description": "Too much",
            "amount_paisa": 150001,
        },
        headers=headers,
    )
    assert too_much.status_code == 400
    assert _ledger(client, headers, customer["id"])["outstanding_paisa"] == 150000

    other = _customer(client, headers, "Bilal")
    _credit(client, headers, other["id"], day, 80000, "Second udhaar")
    exact = _repay(client, headers, other["id"], day, 80000, "Paid in full")
    assert exact["total_paisa"] == 80000
    assert _ledger(client, headers, other["id"])["outstanding_paisa"] == 0
    extra = client.post(
        "/api/transactions",
        json={
            "type": "repayment",
            "customer_id": other["id"],
            "occurred_on": day,
            "description": "After zero",
            "amount_paisa": 1,
        },
        headers=headers,
    )
    assert extra.status_code == 400
    assert _ledger(client, headers, other["id"])["outstanding_paisa"] == 0


def test_other_shop_cannot_edit_or_void_a_credit(client):
    owner, _ = register(client, email="udhaar-owner@example.com", shop="Owner Shop")
    intruder, _ = register(client, email="udhaar-other@example.com", shop="Other Shop")
    day = _as_of(client, owner)
    customer = _customer(client, owner)
    credit = _credit(client, owner, customer["id"], day, 200000)
    _repay(client, owner, customer["id"], day, 50000)
    before = _ledger(client, owner, customer["id"])

    assert client.delete(f"/api/transactions/{credit['id']}", headers=intruder).status_code == 404
    patched = client.patch(
        f"/api/transactions/{credit['id']}",
        json={
            "type": "credit",
            "customer_id": customer["id"],
            "occurred_on": day,
            "description": "Taken",
            "amount_paisa": 100,
        },
        headers=intruder,
    )
    assert patched.status_code == 404
    assert client.get(f"/api/customers/{customer['id']}/ledger", headers=intruder).status_code == 404
    assert _rows(_ledger(client, owner, customer["id"])) == _rows(before)
    assert _ledger(client, owner, customer["id"])["outstanding_paisa"] == 150000
