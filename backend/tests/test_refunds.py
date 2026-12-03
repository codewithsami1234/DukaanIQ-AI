import threading
from datetime import timedelta
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.dates import today
from app.core.errors import AppError
from app.db.base import Base
from app.db.session import install_sqlite_locking
from app.models.entities import Customer, Product, Shop, User
from app.schemas.dto import ItemIn, RefundIn, RefundLineIn, TransactionIn
from app.services.ledger import create_transaction, refund_sale
from tests.conftest import add_product, register


def _today(client, headers):
    response = client.get("/api/dashboard/summary", headers=headers)
    assert response.status_code == 200, response.text
    from datetime import date

    return date.fromisoformat(response.json()["as_of"])


def _sale(client, headers, day, product, quantity, total, kind="sale", customer_id=None):
    body = {
        "type": kind,
        "occurred_on": day.isoformat(),
        "description": kind,
        "items": [
            {
                "product_id": product["id"],
                "product_name": product["name"],
                "unit": product["unit"],
                "quantity_millis": quantity,
                "line_total_paisa": total,
            }
        ],
    }
    if customer_id is not None:
        body["customer_id"] = customer_id
    response = client.post("/api/transactions", json=body, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def _refund(client, headers, sale, day, quantity, total, restore, item_id=None):
    item = item_id if item_id is not None else sale["items"][0]["id"]
    return client.post(
        f"/api/transactions/{sale['id']}/refund",
        headers=headers,
        json={
            "occurred_on": day.isoformat(),
            "lines": [
                {
                    "item_id": item,
                    "quantity_millis": quantity,
                    "line_total_paisa": total,
                    "restore_stock": restore,
                }
            ],
        },
    )


def test_cash_refund_is_partial_then_full_and_does_not_rewrite_the_sale(client):
    headers, _ = register(client, email="refund-cash@example.com")
    day = _today(client, headers)
    product = add_product(client, headers, stock_millis=0, purchase_price_paisa=10000, low_stock_millis=0)
    purchase = client.post(
        "/api/transactions",
        headers=headers,
        json={
            "type": "purchase",
            "occurred_on": (day - timedelta(days=1)).isoformat(),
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
    )
    assert purchase.status_code == 201, purchase.text
    sale = _sale(client, headers, day - timedelta(days=1), product, 5000, 80000)
    original_cost = sale["items"][0]["cost_paisa"]
    original_total = sale["total_paisa"]
    yesterday = client.get(f"/api/reports/daily?day={(day - timedelta(days=1)).isoformat()}", headers=headers).json()

    partial = _refund(client, headers, sale, day, 2500, 40000, True)
    assert partial.status_code == 201, partial.text
    body = partial.json()
    assert body["type"] == "refund"
    assert body["refund_of_id"] == sale["id"]
    assert body["total_paisa"] == 40000
    assert body["items"][0]["cost_paisa"] == (original_cost * 2500 + 5000 // 2) // 5000
    stored = client.get(f"/api/transactions/{sale['id']}", headers=headers).json()
    assert stored["total_paisa"] == original_total
    assert stored["items"][0]["cost_paisa"] == original_cost
    assert stored["items"][0]["quantity_millis"] == 5000
    stock = client.get(f"/api/products/{product['id']}", headers=headers).json()
    assert stock["stock_millis"] == 7500
    still_yesterday = client.get(f"/api/reports/daily?day={(day - timedelta(days=1)).isoformat()}", headers=headers).json()
    assert still_yesterday["sales_paisa"] == yesterday["sales_paisa"]
    assert still_yesterday["cogs_paisa"] == yesterday["cogs_paisa"]
    today_report = client.get(f"/api/reports/daily?day={day.isoformat()}", headers=headers).json()
    assert today_report["sales_paisa"] == -40000
    assert today_report["cogs_paisa"] == -body["items"][0]["cost_paisa"]

    rest = _refund(client, headers, sale, day, 2500, 40000, False)
    assert rest.status_code == 201, rest.text
    assert rest.json()["items"][0]["cost_paisa"] == 0
    assert client.get(f"/api/products/{product['id']}", headers=headers).json()["stock_millis"] == 7500
    duplicate = _refund(client, headers, sale, day, 2500, 40000, True)
    assert duplicate.status_code == 400
    assert "still available" in duplicate.json()["detail"]
    over = _refund(client, headers, sale, day, 1, 1, False)
    assert over.status_code == 400


def test_returned_and_unreturned_lines_on_one_refund(client):
    headers, _ = register(client, email="refund-lines@example.com")
    day = _today(client, headers)
    first = add_product(client, headers, name="Atta", stock_millis=5000, purchase_price_paisa=10000, low_stock_millis=0)
    second = add_product(client, headers, name="Chawal", stock_millis=5000, purchase_price_paisa=20000, low_stock_millis=0)
    sale = client.post(
        "/api/transactions",
        headers=headers,
        json={
            "type": "sale",
            "occurred_on": day.isoformat(),
            "items": [
                {"product_id": first["id"], "product_name": "Atta", "unit": "kg", "quantity_millis": 2000, "line_total_paisa": 30000},
                {"product_id": second["id"], "product_name": "Chawal", "unit": "kg", "quantity_millis": 2000, "line_total_paisa": 50000},
            ],
        },
    )
    assert sale.status_code == 201, sale.text
    saved = sale.json()
    response = client.post(
        f"/api/transactions/{saved['id']}/refund",
        headers=headers,
        json={
            "occurred_on": day.isoformat(),
            "lines": [
                {"item_id": saved["items"][0]["id"], "quantity_millis": 2000, "line_total_paisa": 30000, "restore_stock": True},
                {"item_id": saved["items"][1]["id"], "quantity_millis": 2000, "line_total_paisa": 50000, "restore_stock": False},
            ],
        },
    )
    assert response.status_code == 201, response.text
    assert client.get(f"/api/products/{first['id']}", headers=headers).json()["stock_millis"] == 5000
    assert client.get(f"/api/products/{second['id']}", headers=headers).json()["stock_millis"] == 3000
    costs = {item["product_name"]: item["cost_paisa"] for item in response.json()["items"]}
    assert costs["Atta"] == saved["items"][0]["cost_paisa"]
    assert costs["Chawal"] == 0


def test_credit_refund_updates_udhaar_and_blocks_a_negative_balance(client):
    headers, _ = register(client, email="refund-credit@example.com")
    day = _today(client, headers)
    product = add_product(client, headers, stock_millis=10000, purchase_price_paisa=10000, low_stock_millis=0)
    customer = client.post("/api/customers", json={"name": "Ali", "phone": "03001112233"}, headers=headers).json()
    sale = _sale(client, headers, day, product, 5000, 80000, kind="credit", customer_id=customer["id"])
    refunded = _refund(client, headers, sale, day, 2000, 30000, True)
    assert refunded.status_code == 201, refunded.text
    ledger = client.get(f"/api/customers/{customer['id']}/ledger", headers=headers).json()
    assert ledger["outstanding_paisa"] == 50000
    repayment = client.post(
        "/api/transactions",
        headers=headers,
        json={"type": "repayment", "customer_id": customer["id"], "occurred_on": day.isoformat(), "amount_paisa": 40000},
    )
    assert repayment.status_code == 201, repayment.text
    too_much = _refund(client, headers, sale, day, 3000, 50000, False)
    assert too_much.status_code == 400
    assert "outstanding udhaar negative" in too_much.json()["detail"]
    assert client.get(f"/api/customers/{customer['id']}/ledger", headers=headers).json()["outstanding_paisa"] == 10000
    blocked = client.delete(f"/api/transactions/{sale['id']}", headers=headers)
    assert blocked.status_code == 409
    assert client.get(f"/api/transactions/{sale['id']}", headers=headers).json()["status"] == "confirmed"


def test_integer_paisa_refund_uses_the_original_cost(client):
    headers, _ = register(client, email="refund-paisa@example.com")
    day = _today(client, headers)
    product = add_product(client, headers, stock_millis=0, purchase_price_paisa=0, low_stock_millis=0)
    purchase = client.post(
        "/api/transactions",
        headers=headers,
        json={
            "type": "purchase",
            "occurred_on": day.isoformat(),
            "items": [
                {"product_id": product["id"], "product_name": "Cheeni", "unit": "kg", "quantity_millis": 3000, "line_total_paisa": 100}
            ],
        },
    )
    assert purchase.status_code == 201, purchase.text
    sale = _sale(client, headers, day, product, 3000, 150)
    assert sale["items"][0]["cost_paisa"] == 100
    refunded = _refund(client, headers, sale, day, 1000, 50, True)
    assert refunded.status_code == 201, refunded.text
    assert refunded.json()["items"][0]["cost_paisa"] == 33
    assert client.get(f"/api/transactions/{sale['id']}", headers=headers).json()["items"][0]["cost_paisa"] == 100
    report = client.get(f"/api/reports/daily?day={day.isoformat()}", headers=headers).json()
    assert report["inventory_valuation_paisa"] == 33


def test_another_shop_cannot_refund(client):
    headers, _ = register(client, email="refund-owner@example.com")
    other, _ = register(client, email="refund-other@example.com", shop="Other Shop")
    day = _today(client, headers)
    product = add_product(client, headers, stock_millis=5000, purchase_price_paisa=10000, low_stock_millis=0)
    sale = _sale(client, headers, day, product, 1000, 15000)
    denied = _refund(client, other, sale, day, 1000, 15000, True)
    assert denied.status_code == 404


def test_concurrent_full_refunds_apply_once(tmp_path: Path):
    engine = create_engine("sqlite:///" + (tmp_path / "refund.db").resolve().as_posix(), connect_args={"check_same_thread": False})
    install_sqlite_locking(engine)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    db = Session()
    user = User(email="refund-race@example.com", password_hash="x")
    db.add(user)
    db.flush()
    shop = Shop(user_id=user.id, name="Race", owner_name="R", phone="03001234567", category="Grocery", currency="PKR")
    db.add(shop)
    db.flush()
    product = Product(
        shop_id=shop.id,
        name="Cheeni",
        unit="kg",
        stock_millis=1000,
        purchase_price_paisa=10000,
        inventory_cost_paisa=10000,
        selling_price_paisa=15000,
        low_stock_millis=0,
    )
    db.add(product)
    db.commit()
    sale = create_transaction(
        db,
        shop,
        TransactionIn(
            type="sale",
            occurred_on=today(),
            items=[ItemIn(product_id=product.id, product_name="Cheeni", unit="kg", quantity_millis=1000, line_total_paisa=15000)],
        ),
    )
    item_id = sale.items[0].id
    shop_id = shop.id
    db.close()

    barrier = threading.Barrier(2)
    outcomes: list[str] = []

    def once() -> None:
        barrier.wait(timeout=10)
        session = Session()
        try:
            current = session.get(Shop, shop_id)
            refund_sale(
                session,
                current,
                sale.id,
                RefundIn(
                    occurred_on=today(),
                    lines=[RefundLineIn(item_id=item_id, quantity_millis=1000, line_total_paisa=15000, restore_stock=True)],
                ),
            )
            outcomes.append("refunded")
        except AppError:
            session.rollback()
            outcomes.append("rejected")
        finally:
            session.close()

    threads = [threading.Thread(target=once), threading.Thread(target=once)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    check = Session()
    saved = check.get(Product, product.id)
    assert sorted(outcomes) == ["refunded", "rejected"]
    assert saved.stock_millis == 1000
    assert saved.inventory_cost_paisa == 10000
    check.close()
