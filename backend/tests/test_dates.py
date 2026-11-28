from datetime import date, datetime, timezone

from app.core.dates import business_date, today, zone
from tests.conftest import add_product, register


def test_zone_is_asia_karachi():
    assert getattr(zone(), "key", None) == "Asia/Karachi"


def test_business_date_around_midnight_and_month_end():
    utc = timezone.utc
    assert business_date(datetime(2026, 11, 27, 18, 59, tzinfo=utc)) == date(2026, 11, 27)
    assert business_date(datetime(2026, 11, 27, 19, 0, tzinfo=utc)) == date(2026, 11, 28)
    assert business_date(datetime(2026, 11, 30, 18, 59, tzinfo=utc)) == date(2026, 11, 30)
    assert business_date(datetime(2026, 11, 30, 19, 0, tzinfo=utc)) == date(2026, 12, 1)
    assert business_date(datetime(2026, 12, 31, 18, 59, tzinfo=utc)) == date(2026, 12, 31)
    assert business_date(datetime(2026, 12, 31, 19, 0, tzinfo=utc)) == date(2027, 1, 1)
    assert today() == business_date(datetime.now(utc))


def test_reports_and_assistant_use_karachi_date(client, monkeypatch):
    karachi_day = date(2026, 12, 1)
    monkeypatch.setattr("app.core.dates.today", lambda: karachi_day)
    monkeypatch.setattr("app.services.analytics.today", lambda: karachi_day)
    monkeypatch.setattr("app.services.assistant.today", lambda: karachi_day)
    headers, _body = register(client, email="dates@example.com", shop="Date Shop")
    add_product(client, headers, name="Cheeni", unit="kg", stock_millis=10000, purchase_price_paisa=10000)

    summary = client.get("/api/dashboard/summary", headers=headers)
    assert summary.status_code == 200
    assert summary.json()["as_of"] == "2026-12-01"

    monthly = client.get("/api/reports/monthly", headers=headers)
    assert monthly.status_code == 200
    assert monthly.json()["period_start"] == "2026-12-01"
    assert monthly.json()["period_end"] == "2026-12-01"

    parsed = client.post(
        "/api/ai/parse",
        json={"text": "Today I sold 5 kg sugar for Rs 750"},
        headers=headers,
    )
    assert parsed.status_code == 200, parsed.text
    draft = parsed.json()["draft"]
    assert draft["occurred_on"] == "2026-12-01"
    assert draft["date_assumed"] is False
    assert draft["items"][0]["product_name"] == "Cheeni"
    assert draft["items"][0]["product_id"] is not None
    assert draft["items"][0]["quantity_millis"] == 5000
    assert draft["items"][0]["line_total_paisa"] == 75000
    assert client.get("/api/transactions", headers=headers).json()["total"] == 0
    assert client.get("/api/products?q=Cheeni", headers=headers).json()["total"] == 1


def test_sugar_aliases_use_saved_product_name(client):
    headers, _body = register(client, email="alias@example.com", shop="Alias Shop")
    product = add_product(client, headers, name="Cheeni", unit="kg", stock_millis=20000, purchase_price_paisa=10000)
    for sentence in (
        "Today I sold 5 kg SUGAR for Rs 750",
        "Today I sold 5 kg chini for Rs 750",
        "Today I sold 5 kg Cheeni for Rs 750",
    ):
        parsed = client.post("/api/ai/parse", json={"text": sentence}, headers=headers)
        assert parsed.status_code == 200, parsed.text
        item = parsed.json()["draft"]["items"][0]
        assert item["product_name"] == "Cheeni"
        assert item["product_id"] == product["id"]
        assert item["matched"] is True
    missing_price = client.post("/api/ai/parse", json={"text": "Today sale of 500kg sugar"}, headers=headers)
    assert missing_price.json()["draft"]["clarification"] == "Selling price is missing for 500 kg Cheeni."
    assert missing_price.json()["draft"]["items"] == []
    assert missing_price.json()["suggestion_id"] is None
    products = client.get("/api/products", headers=headers).json()
    assert products["total"] == 1
    assert products["items"][0]["name"] == "Cheeni"
    assert products["items"][0]["stock_millis"] == 20000
