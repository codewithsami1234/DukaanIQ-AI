import threading
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.errors import AppError
from app.db.base import Base
from app.db.session import install_sqlite_locking
from app.models.entities import Shop, User
from app.schemas.dto import CustomerIn
from app.services.catalog import create_customer
from tests.conftest import register


def test_same_name_warns_until_confirmed_and_histories_stay_separate(client):
    headers, _ = register(client, email="dup-name@example.com")
    first = client.post("/api/customers", json={"name": "Ali", "phone": "03001112233"}, headers=headers)
    assert first.status_code == 201, first.text
    again = client.post("/api/customers", json={"name": "ali", "phone": "03009998877"}, headers=headers)
    assert again.status_code == 409
    assert "different person" in again.json()["detail"]
    assert again.json()["matches"][0]["id"] == first.json()["id"]
    confirmed = client.post(
        "/api/customers",
        json={"name": "Ali", "phone": "03009998877", "confirm_duplicate": True, "notes": "second person"},
        headers=headers,
    )
    assert confirmed.status_code == 201, confirmed.text
    assert confirmed.json()["id"] != first.json()["id"]
    day = client.get("/api/dashboard/summary", headers=headers).json()["as_of"]
    posted = client.post(
        "/api/transactions",
        headers=headers,
        json={"type": "credit", "customer_id": confirmed.json()["id"], "occurred_on": day, "amount_paisa": 25000},
    )
    assert posted.status_code == 201, posted.text
    assert client.get(f"/api/customers/{first.json()['id']}/ledger", headers=headers).json()["outstanding_paisa"] == 0
    assert client.get(f"/api/customers/{confirmed.json()['id']}/ledger", headers=headers).json()["outstanding_paisa"] == 25000


def test_same_name_and_phone_are_allowed_in_another_shop(client):
    headers, _ = register(client, email="dup-a@example.com")
    other, _ = register(client, email="dup-b@example.com", shop="Second Store")
    created = client.post("/api/customers", json={"name": "Ahmed", "phone": "03001234567"}, headers=headers)
    copied = client.post("/api/customers", json={"name": "Ahmed", "phone": "03001234567"}, headers=other)
    assert created.status_code == 201
    assert copied.status_code == 201
    assert created.json()["id"] != copied.json()["id"]


def test_same_phone_with_a_different_name_stays_a_different_customer(client):
    headers, _ = register(client, email="dup-phone@example.com")
    first = client.post("/api/customers", json={"name": "Sara", "phone": "03005556677"}, headers=headers)
    second = client.post("/api/customers", json={"name": "Sana", "phone": "03005556677"}, headers=headers)
    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert first.json()["id"] != second.json()["id"]
    same = client.post("/api/customers", json={"name": "Sara", "phone": "03001110000"}, headers=headers)
    assert same.status_code == 409
    assert same.json()["matches"][0]["id"] == first.json()["id"]


def test_parser_does_not_pick_one_of_two_customers_with_the_same_name(client):
    headers, _ = register(client, email="dup-parse@example.com")
    client.post("/api/customers", json={"name": "Ali", "phone": "03001112233"}, headers=headers)
    client.post(
        "/api/customers",
        json={"name": "Ali", "phone": "03002223344", "confirm_duplicate": True},
        headers=headers,
    )
    parsed = client.post("/api/ai/parse", json={"text": "Ali ne 2000 rupay udhaar liye."}, headers=headers)
    assert parsed.status_code == 200, parsed.text
    body = parsed.json()
    assert body["suggestion_id"] is None
    assert body["draft"]["customer_id"] is None
    assert body["draft"]["needs_clarification"] is True
    assert "Which customer" in body["draft"]["clarification"]


def test_concurrent_customer_create_does_not_insert_two_unconfirmed_names(tmp_path: Path):
    engine = create_engine("sqlite:///" + (tmp_path / "customers.db").resolve().as_posix(), connect_args={"check_same_thread": False})
    install_sqlite_locking(engine)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    db = Session()
    user = User(email="dup-race@example.com", password_hash="x")
    db.add(user)
    db.flush()
    shop = Shop(user_id=user.id, name="Race", owner_name="R", phone="03001234567", category="Grocery", currency="PKR")
    db.add(shop)
    db.commit()
    shop_id = shop.id
    db.close()
    barrier = threading.Barrier(2)
    outcomes: list[str] = []

    def once() -> None:
        barrier.wait(timeout=10)
        session = Session()
        try:
            create_customer(session, session.get(Shop, shop_id), CustomerIn(name="Ali", phone=""))
            outcomes.append("created")
        except AppError as exc:
            outcomes.append(f"rejected:{exc.status_code}")
        finally:
            session.close()

    threads = [threading.Thread(target=once), threading.Thread(target=once)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    check = Session()
    rows = check.query(User).count()
    from app.models.entities import Customer

    customers = check.query(Customer).filter(Customer.shop_id == shop_id).all()
    assert sorted(outcomes) == ["created", "rejected:409"]
    assert len(customers) == 1
    assert rows == 1
    check.close()
