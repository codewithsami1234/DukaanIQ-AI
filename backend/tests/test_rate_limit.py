from app.core.config import get_settings
from app.core.rate_limit import limiter
from tests.conftest import register


def _clock(monkeypatch, start: float = 1_000.0) -> dict:
    state = {"now": start}
    monkeypatch.setattr(limiter, "now", lambda: state["now"])
    return state


def test_normal_login_and_parse_stay_under_the_limit(client):
    headers, _ = register(client, email="limits-ok@example.com")
    again = client.post("/api/auth/login", json={"email": "limits-ok@example.com", "password": "password123"})
    assert again.status_code == 200
    parsed = client.post("/api/ai/parse", json={"text": "5 cheeni biki"}, headers=headers)
    assert parsed.status_code == 200


def test_login_register_and_parse_limits_return_429_and_then_reset(client, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "login_rate_limit", 2)
    monkeypatch.setattr(settings, "login_rate_window_seconds", 60)
    monkeypatch.setattr(settings, "register_rate_limit", 1)
    monkeypatch.setattr(settings, "register_rate_window_seconds", 60)
    monkeypatch.setattr(settings, "parse_rate_limit", 2)
    monkeypatch.setattr(settings, "parse_rate_window_seconds", 60)
    clock = _clock(monkeypatch)
    register(client, email="limited@example.com")

    first = client.post("/api/auth/login", json={"email": "limited@example.com", "password": "wrong-password"})
    second = client.post("/api/auth/login", json={"email": "limited@example.com", "password": "wrong-password"})
    blocked = client.post("/api/auth/login", json={"email": "limited@example.com", "password": "password123"})
    assert first.status_code == 401
    assert second.status_code == 401
    assert blocked.status_code == 429
    assert blocked.json()["detail"] == "Too many attempts. Try again later."
    assert blocked.headers["retry-after"]

    other = client.post(
        "/api/auth/register",
        json={
            "email": "second-limit@example.com",
            "password": "password123",
            "shop_name": "Second",
            "owner_name": "Noor",
            "phone": "03001234567",
            "category": "Grocery",
            "currency": "PKR",
        },
    )
    assert other.status_code == 429

    headers = client.post("/api/auth/login", json={"email": "limited@example.com", "password": "password123"})
    assert headers.status_code == 429
    signed = None
    clock["now"] += 61
    signed = client.post("/api/auth/login", json={"email": "limited@example.com", "password": "password123"})
    assert signed.status_code == 200, signed.text
    auth = {"Authorization": f"Bearer {signed.json()['access_token']}"}
    assert client.post("/api/ai/parse", json={"text": "hello"}, headers=auth).status_code == 200
    assert client.post("/api/ai/parse", json={"text": "hello again"}, headers=auth).status_code == 200
    crowded = client.post("/api/ai/parse", json={"text": "hello third"}, headers=auth)
    assert crowded.status_code == 429
    clock["now"] += 61
    assert client.post("/api/ai/parse", json={"text": "hello after"}, headers=auth).status_code == 200
    opened = client.post(
        "/api/auth/register",
        json={
            "email": "after-window@example.com",
            "password": "password123",
            "shop_name": "After",
            "owner_name": "Noor",
            "phone": "03001234567",
            "category": "Grocery",
            "currency": "PKR",
        },
    )
    assert opened.status_code == 201, opened.text
