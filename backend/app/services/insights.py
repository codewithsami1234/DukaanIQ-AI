from datetime import timedelta

from sqlalchemy.orm import Session

from app.ai.orchestrator import explain
from app.ai.parser import detect_language
from app.core.dates import month_bounds, shift_month, today
from app.core.money import format_money, format_qty
from app.models.entities import Customer, Product, Shop
from app.services.accounting import (
    cogs_paisa,
    expense_paisa,
    load_transactions,
    outstanding_by_customer,
    outstanding_paisa,
    profit_paisa,
    purchase_paisa,
    revenue_paisa,
    top_products,
)


def _money(shop: Shop, paisa: int) -> str:
    return format_money(paisa, shop.currency)


def answer_question(db: Session, shop: Shop, question: str) -> dict:
    language = detect_language(question)
    if language == "urdu":
        language = "roman_urdu"
    intent = _intent(question.casefold())
    current = today()
    if intent == "top_product":
        return _top_product(db, shop, current, language)
    if intent == "restock":
        return _restock(db, shop, language)
    if intent == "outstanding":
        return _outstanding(db, shop, language)
    if intent == "expenses":
        return _expenses(db, shop, current, language)
    if intent == "compare":
        return _compare(db, shop, current, language)
    if intent == "earned_today":
        return _earned(db, shop, current, language)
    return {
        "answer": explain("unknown", {}, language),
        "language": language,
        "data_available": False,
        "intent": "unknown",
        "period_start": None,
        "period_end": None,
        "facts": [],
        "rows": [],
    }


def _intent(text: str) -> str:
    if any(token in text for token in ("compare", "last month", "pichle mahine", "pichlay mahine", "is mahine")):
        return "compare"
    if any(token in text for token in ("restock", "low stock", "khatam", "reorder", "stock khatam")):
        return "restock"
    if any(token in text for token in ("outstanding", "udhaar", "udhar", "qarz", "credit")):
        return "outstanding"
    if any(token in text for token in ("expense", "kharcha", "bill")):
        return "expenses"
    if any(token in text for token in ("which product", "top", "most", "zyada", "konsa", "sab se")):
        return "top_product"
    if any(token in text for token in ("earn", "kamai", "kamaya", "profit", "sale", "aaj", "today", "how much")):
        return "earned_today"
    return "unknown"


def _earned(db: Session, shop: Shop, current, language: str) -> dict:
    txs = load_transactions(db, shop.id, current, current)
    sales = revenue_paisa(txs)
    cogs = cogs_paisa(txs)
    expenses = expense_paisa(txs)
    purchases = purchase_paisa(txs)
    profit = profit_paisa(txs)
    values = {
        "date": current.isoformat(),
        "sales": _money(shop, sales),
        "cogs": _money(shop, cogs),
        "expenses": _money(shop, expenses),
        "profit": _money(shop, profit),
        "purchases": _money(shop, purchases),
    }
    key = "earned_today_with_purchases" if purchases else "earned_today"
    return {
        "answer": explain(key, values, language),
        "language": language,
        "data_available": True,
        "intent": "earned_today",
        "period_start": current.isoformat(),
        "period_end": current.isoformat(),
        "facts": [
            {"label": "Sales", "paisa": sales},
            {"label": "Cost of goods", "paisa": cogs},
            {"label": "Expenses", "paisa": expenses},
            {"label": "Estimated profit", "paisa": profit},
            {"label": "Stock purchases (not an expense)", "paisa": purchases},
        ],
        "rows": [],
    }


def _top_product(db: Session, shop: Shop, current, language: str) -> dict:
    start = current - timedelta(days=6)
    txs = load_transactions(db, shop.id, start, current)
    ranked = top_products(txs, limit=5)
    if not ranked:
        return {
            "answer": explain("top_product_empty", {"start": start.isoformat(), "end": current.isoformat()}, language),
            "language": language,
            "data_available": False,
            "intent": "top_product",
            "period_start": start.isoformat(),
            "period_end": current.isoformat(),
            "facts": [],
            "rows": [],
        }
    best = ranked[0]
    return {
        "answer": explain(
            "top_product",
            {
                "start": start.isoformat(),
                "end": current.isoformat(),
                "name": best["name"],
                "qty": format_qty(best["quantity_millis"]),
                "sales": _money(shop, best["sales_paisa"]),
            },
            language,
        ),
        "language": language,
        "data_available": True,
        "intent": "top_product",
        "period_start": start.isoformat(),
        "period_end": current.isoformat(),
        "facts": [
            {"label": "Top product", "text": best["name"]},
            {"label": "Quantity", "text": format_qty(best["quantity_millis"])},
            {"label": "Sales", "paisa": best["sales_paisa"]},
        ],
        "rows": [
            {"name": row["name"], "detail": f"{format_qty(row['quantity_millis'])} {row['unit']}", "paisa": row["sales_paisa"]}
            for row in ranked
        ],
    }


def _restock(db: Session, shop: Shop, language: str) -> dict:
    products = db.query(Product).filter(Product.shop_id == shop.id).order_by(Product.name.asc()).all()
    if not products:
        return {
            "answer": explain("restock_empty", {}, language),
            "language": language,
            "data_available": False,
            "intent": "restock",
            "period_start": None,
            "period_end": None,
            "facts": [],
            "rows": [],
        }
    low = [product for product in products if product.stock_millis <= product.low_stock_millis]
    if not low:
        return {
            "answer": explain("restock_ok", {}, language),
            "language": language,
            "data_available": True,
            "intent": "restock",
            "period_start": None,
            "period_end": None,
            "facts": [{"label": "Low-stock products", "text": "0"}],
            "rows": [],
        }
    names = ", ".join(product.name for product in low)
    return {
        "answer": explain("restock", {"names": names}, language),
        "language": language,
        "data_available": True,
        "intent": "restock",
        "period_start": None,
        "period_end": None,
        "facts": [{"label": "Low-stock products", "text": str(len(low))}],
        "rows": [
            {
                "name": product.name,
                "detail": f"{format_qty(product.stock_millis)} {product.unit} left, alert at {format_qty(product.low_stock_millis)}",
                "paisa": None,
            }
            for product in low
        ],
    }


def _outstanding(db: Session, shop: Shop, language: str) -> dict:
    total = outstanding_paisa(db, shop.id)
    balances = outstanding_by_customer(db, shop.id)
    customers = db.query(Customer).filter(Customer.shop_id == shop.id).all()
    names = {customer.id: customer.name for customer in customers}
    rows = [
        {"name": names.get(customer_id, "Customer"), "detail": "Outstanding", "paisa": amount}
        for customer_id, amount in sorted(balances.items(), key=lambda item: -item[1])
        if amount > 0
    ]
    key = "outstanding_zero" if total == 0 else "outstanding"
    return {
        "answer": explain(key, {"total": _money(shop, total)}, language),
        "language": language,
        "data_available": True,
        "intent": "outstanding",
        "period_start": None,
        "period_end": None,
        "facts": [{"label": "Outstanding udhaar", "paisa": total}],
        "rows": rows,
    }


def _expenses(db: Session, shop: Shop, current, language: str) -> dict:
    start, end = month_bounds(current.year, current.month, current)
    txs = [tx for tx in load_transactions(db, shop.id, start, end) if tx.type == "expense"]
    ranked = sorted(txs, key=lambda tx: tx.total_paisa, reverse=True)[:5]
    month_label = start.strftime("%B %Y")
    if not ranked:
        return {
            "answer": explain("expenses_empty", {"month": month_label}, language),
            "language": language,
            "data_available": True,
            "intent": "expenses",
            "period_start": start.isoformat(),
            "period_end": end.isoformat(),
            "facts": [{"label": "Expenses", "paisa": 0}],
            "rows": [],
        }
    top = ranked[0]
    return {
        "answer": explain(
            "expenses",
            {"month": month_label, "top": top.description or "Expense", "amount": _money(shop, top.total_paisa)},
            language,
        ),
        "language": language,
        "data_available": True,
        "intent": "expenses",
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
        "facts": [{"label": "Expenses this month", "paisa": expense_paisa(load_transactions(db, shop.id, start, end))}],
        "rows": [
            {"name": tx.description or "Expense", "detail": tx.occurred_on.isoformat(), "paisa": tx.total_paisa}
            for tx in ranked
        ],
    }


def _compare(db: Session, shop: Shop, current, language: str) -> dict:
    current_start, current_end = month_bounds(current.year, current.month, current)
    previous_anchor = shift_month(current_start, -1)
    previous_start, previous_end = month_bounds(previous_anchor.year, previous_anchor.month, current)
    current_txs = load_transactions(db, shop.id, current_start, current_end)
    previous_txs = load_transactions(db, shop.id, previous_start, previous_end)
    current_sales = revenue_paisa(current_txs)
    previous_sales = revenue_paisa(previous_txs)
    difference = current_sales - previous_sales
    return {
        "answer": explain(
            "compare",
            {
                "current_sales": _money(shop, current_sales),
                "previous_sales": _money(shop, previous_sales),
                "difference": _money(shop, difference),
            },
            language,
        ),
        "language": language,
        "data_available": True,
        "intent": "compare",
        "period_start": previous_start.isoformat(),
        "period_end": current_end.isoformat(),
        "facts": [
            {"label": "This month sales", "paisa": current_sales},
            {"label": "Last month sales", "paisa": previous_sales},
            {"label": "Sales difference", "paisa": difference},
            {"label": "This month profit", "paisa": profit_paisa(current_txs)},
            {"label": "Last month profit", "paisa": profit_paisa(previous_txs)},
        ],
        "rows": [],
    }
