from datetime import date

from app.ai.parser import parse_text
from tests.conftest import add_product, register


def test_exact_name_beats_a_longer_overlap(client):
    headers, _ = register(client, email="exact-oil@example.com")
    oil = add_product(client, headers, name="Oil", unit="bottle", stock_millis=1000, purchase_price_paisa=10000)
    add_product(client, headers, name="Cooking Oil", unit="bottle", stock_millis=1000, purchase_price_paisa=20000)
    parsed = client.post("/api/ai/parse", json={"text": "Today I sold 1 bottle oil for Rs 150"}, headers=headers)
    assert parsed.status_code == 200, parsed.text
    item = parsed.json()["draft"]["items"][0]
    assert item["product_id"] == oil["id"]
    assert item["product_name"] == "Oil"
    assert item["matched"] is True


def test_one_longer_name_can_match_a_single_word(client):
    headers, _ = register(client, email="only-oil@example.com")
    cooking = add_product(client, headers, name="Cooking Oil", unit="bottle", stock_millis=1000, purchase_price_paisa=20000)
    parsed = client.post("/api/ai/parse", json={"text": "Today I sold 1 bottle oil for Rs 150"}, headers=headers)
    item = parsed.json()["draft"]["items"][0]
    assert item["product_id"] == cooking["id"]
    assert item["product_name"] == "Cooking Oil"


def test_overlapping_names_are_not_guessed(client):
    headers, _ = register(client, email="two-oils@example.com")
    add_product(client, headers, name="Cooking Oil", unit="bottle", stock_millis=1000, purchase_price_paisa=20000)
    add_product(client, headers, name="Hair Oil", unit="bottle", stock_millis=1000, purchase_price_paisa=30000)
    parsed = client.post("/api/ai/parse", json={"text": "Today I sold 1 bottle oil for Rs 150"}, headers=headers)
    draft = parsed.json()["draft"]
    assert draft["recognized"] is False
    assert draft["needs_clarification"] is True
    assert "Cooking Oil" in draft["clarification"]
    assert "Hair Oil" in draft["clarification"]
    assert parsed.json()["suggestion_id"] is None
    assert draft["items"][0]["product_id"] is None


def test_two_customers_are_not_merged_into_the_first():
    sale = parse_text("Ali ne 500 ka saman liya aur Ahmed ne 700 ka saman liya", date(2026, 12, 3))
    assert sale.recognized is False
    assert sale.customer_name is None
    assert sale.amount_paisa is None
    assert sale.items == []
    assert "Ali" in sale.clarification
    assert "Ahmed" in sale.clarification

    credit = parse_text("Ali ko 1000 udhaar diya aur Ahmed ko 500 udhaar diya", date(2026, 12, 3))
    assert credit.recognized is False
    assert credit.customer_name is None
    assert credit.amount_paisa is None
    assert "Ali" in credit.clarification
    assert "Ahmed" in credit.clarification


def test_one_customer_is_still_attached():
    draft = parse_text("Ali ne 500 rupay udhaar liye", date(2026, 12, 3))
    assert draft.customer_name == "Ali"
    assert draft.type == "credit"
    assert draft.amount_paisa == 50000
    assert draft.needs_clarification is False
