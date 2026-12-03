from datetime import date

from app.ai.parser import amounts_are_grounded, parse_text

TODAY = date(2026, 12, 3)


def test_supported_phrases_keep_the_written_figures():
    sale = parse_text("aadha kilo cheeni 100 rupay ki biki", TODAY)
    assert sale.recognized is True
    assert sale.type == "sale"
    assert sale.items[0].product_name == "Cheeni"
    assert sale.items[0].quantity_millis == 500
    assert sale.items[0].line_total_paisa == 10000
    assert amounts_are_grounded("aadha kilo cheeni 100 rupay ki biki", sale)

    counted = parse_text("paanch bread 200 ki bechi", TODAY)
    assert counted.type == "sale"
    assert counted.items[0].quantity_millis == 5000
    assert counted.items[0].line_total_paisa == 20000
    assert amounts_are_grounded("paanch bread 200 ki bechi", counted)

    hundreds = parse_text("Received five hundred rupees from Ali", TODAY)
    assert hundreds.type == "repayment"
    assert hundreds.customer_name == "Ali"
    assert hundreds.amount_paisa == 50000
    assert hundreds.items == []
    assert amounts_are_grounded("Received five hundred rupees from Ali", hundreds)

    credit = parse_text("Ali ko 1000 udhaar diya", TODAY)
    assert credit.type == "credit"
    assert credit.customer_name == "Ali"
    assert credit.amount_paisa == 100000
    assert credit.items == []

    yesterday = parse_text("kal 1 packet chai 50 rupay ki biki", TODAY)
    assert yesterday.occurred_on == date(2026, 12, 2)
    assert yesterday.date_assumed is False
    assert any("previous business day" in note or "pichla" in note for note in yesterday.notes)


def test_ambiguous_phrases_ask_instead_of_choosing():
    choice = parse_text("5 ya 10 bread 200 ki biki", TODAY)
    assert choice.recognized is False
    assert choice.items == []
    assert choice.amount_paisa is None
    assert "quantity" in (choice.clarification or "").lower() or "miqdar" in (choice.clarification or "").lower()

    people = parse_text("Received 500 rupees from Ali and from Ahmed", TODAY)
    assert people.recognized is False
    assert people.customer_name is None
    assert people.amount_paisa is None
    assert "Ali" in (people.clarification or "")
    assert "Ahmed" in (people.clarification or "")

    mixed = parse_text("Ali ne 500 ka saman liya aur Ahmed ne 700 ka saman liya", TODAY)
    assert mixed.recognized is False
    assert mixed.customer_name is None
    assert mixed.items == []
