from datetime import date

from app.ai.parser import amounts_are_grounded, parse_text

TODAY = date(2026, 11, 27)


def test_demo_sentence_extracts_two_sales():
    text = "Aaj 5 kilo cheeni 750 rupay ki biki aur 2 oil bottles 1200 rupay ki biki."
    draft = parse_text(text, TODAY)
    assert draft.recognized is True
    assert draft.needs_clarification is False
    assert draft.type == "sale"
    assert draft.occurred_on == TODAY
    assert draft.date_assumed is False
    assert [(item.product_name, item.quantity_millis, item.unit, item.line_total_paisa) for item in draft.items] == [
        ("Cheeni", 5000, "kg", 75000),
        ("Oil", 2000, "bottle", 120000),
    ]
    assert amounts_are_grounded(text, draft)


def test_prompt_examples():
    sale = parse_text("Aaj 10 bread 500 rupay ki bechi.", TODAY)
    assert sale.type == "sale"
    assert sale.items[0].product_name == "Bread"
    assert sale.items[0].quantity_millis == 10000
    assert sale.items[0].line_total_paisa == 50000

    credit = parse_text("Ali ne 2000 rupay udhaar liye.", TODAY)
    assert credit.type == "credit"
    assert credit.customer_name == "Ali"
    assert credit.amount_paisa == 200000
    assert credit.items == []

    expense = parse_text("Shop ka bijli bill 3500 rupay pay kiya.", TODAY)
    assert expense.type == "expense"
    assert expense.amount_paisa == 350000
    assert expense.items == []
    assert "Bijli" in (expense.description or "")

    purchase = parse_text("20 oil bottles 9000 rupay mein purchase ki.", TODAY)
    assert purchase.type == "purchase"
    assert purchase.items[0].product_name == "Oil"
    assert purchase.items[0].quantity_millis == 20000
    assert purchase.items[0].line_total_paisa == 900000
    assert amounts_are_grounded("20 oil bottles 9000 rupay mein purchase ki.", purchase)


def test_english_sale_and_repayment():
    sold = parse_text("Sold 10 bread for 500 rupees", TODAY)
    assert sold.type == "sale"
    assert sold.items[0].product_name == "Bread"
    assert sold.items[0].line_total_paisa == 50000

    repay = parse_text("Ahmed ne 500 rupay wapas kiye", TODAY)
    assert repay.type == "repayment"
    assert repay.customer_name == "Ahmed"
    assert repay.amount_paisa == 50000
    assert repay.items == []


def test_missing_price_is_not_invented():
    draft = parse_text("5 cheeni biki", TODAY)
    assert draft.recognized is False
    assert draft.amount_paisa is None
    assert draft.items == []
    assert draft.clarification
    assert amounts_are_grounded("5 cheeni biki", draft)


def test_unknown_text_has_no_amounts():
    draft = parse_text("hello shop", TODAY)
    assert draft.recognized is False
    assert draft.type is None
    assert draft.amount_paisa is None
    assert draft.items == []


def test_yesterday_and_packet_unit():
    draft = parse_text("kal 3 packet chai 450 rupay ki biki", TODAY)
    assert draft.occurred_on == date(2026, 11, 26)
    assert draft.items[0].product_name == "Chai"
    assert draft.items[0].unit == "packet"
    assert draft.items[0].quantity_millis == 3000
    assert draft.items[0].line_total_paisa == 45000


def test_mixed_types_ask_for_one_transaction():
    draft = parse_text("5 cheeni 100 biki aur bijli bill 50 rupay", TODAY)
    assert draft.recognized is False
    assert draft.items == []
    assert draft.amount_paisa is None


def test_sugar_sale_asks_only_for_what_is_missing():
    vague = parse_text("Today sale of sugar?", TODAY)
    assert vague.recognized is False
    assert vague.items == []
    assert vague.amount_paisa is None
    assert vague.clarification == "Quantity and selling price are missing for Sugar."
    assert vague.occurred_on == TODAY
    assert vague.date_assumed is False

    priced = parse_text("Today sale of 500kg sugar", TODAY)
    assert priced.recognized is False
    assert priced.items == []
    assert priced.amount_paisa is None
    assert priced.clarification == "Selling price is missing for 500 kg Sugar."
    assert "quantity" not in (priced.clarification or "").lower()

    complete = parse_text("Today I sold 5 kg sugar for Rs 750", TODAY)
    assert complete.recognized is True
    assert complete.needs_clarification is False
    assert complete.type == "sale"
    assert complete.items[0].product_name == "Sugar"
    assert complete.items[0].quantity_millis == 5000
    assert complete.items[0].unit == "kg"
    assert complete.items[0].line_total_paisa == 75000
    assert complete.amount_paisa == 75000
    assert amounts_are_grounded("Today I sold 5 kg sugar for Rs 750", complete)


def test_external_amount_not_in_text_is_rejected():
    text = "Aaj 10 bread 500 rupay ki bechi."
    draft = parse_text(text, TODAY)
    draft.items[0].line_total_paisa = 99900
    assert amounts_are_grounded(text, draft) is False
