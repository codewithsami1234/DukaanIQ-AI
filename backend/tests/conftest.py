import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["JWT_SECRET"] = "test-secret-key"
os.environ["AI_PROVIDER"] = "local"
os.environ["APP_TIMEZONE"] = "Asia/Karachi"

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def _reset_rate_limits():
    from app.core.rate_limit import limiter

    limiter.clear()
    yield
    limiter.clear()


@pytest.fixture()
def client():
    from app.db.base import Base
    from app.db.migrate import apply_migrations
    from app.db.session import engine
    from app.main import app

    Base.metadata.drop_all(bind=engine)
    apply_migrations(engine)
    with TestClient(app) as test_client:
        yield test_client


def register(client: TestClient, email: str = "owner@example.com", shop: str = "Noor General Store") -> dict:
    response = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "password123",
            "shop_name": shop,
            "owner_name": "Noor Ahmed",
            "phone": "03001234567",
            "category": "Grocery",
            "currency": "PKR",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert "access_token" not in body
    signed_in = client.post("/api/auth/login", json={"email": email, "password": "password123"})
    assert signed_in.status_code == 200, signed_in.text
    return {"Authorization": f"Bearer {signed_in.json()['access_token']}"}, body


def add_product(client: TestClient, headers: dict, **overrides) -> dict:
    body = {
        "name": "Cheeni",
        "category": "Grocery",
        "unit": "kg",
        "stock_millis": 0,
        "purchase_price_paisa": 10000,
        "selling_price_paisa": 15000,
        "low_stock_millis": 2000,
    }
    body.update(overrides)
    response = client.post("/api/products", json=body, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()
