"""Shop accounting.

Profit = sales revenue - cost of goods sold - operating expenses.

Inventory purchases increase stock. They are not expenses and are not subtracted
again on top of cost of goods sold. Cash udhaar and repayments are not revenue.
"""

from collections import defaultdict
from datetime import date

from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.entities import CreditEntry, Product, Transaction


def load_transactions(
    db: Session,
    shop_id: int,
    start: date | None = None,
    end: date | None = None,
    confirmed_only: bool = True,
) -> list[Transaction]:
    query = (
        db.query(Transaction)
        .options(selectinload(Transaction.items), joinedload(Transaction.customer))
        .filter(Transaction.shop_id == shop_id)
    )
    if confirmed_only:
        query = query.filter(Transaction.status == "confirmed")
    if start is not None:
        query = query.filter(Transaction.occurred_on >= start)
    if end is not None:
        query = query.filter(Transaction.occurred_on <= end)
    return query.order_by(Transaction.occurred_on.asc(), Transaction.id.asc()).all()


def is_revenue(tx: Transaction) -> bool:
    if tx.status != "confirmed":
        return False
    if tx.type == "sale":
        return True
    return tx.type == "credit" and len(tx.items) > 0


def revenue_paisa(transactions: list[Transaction]) -> int:
    return sum(tx.total_paisa for tx in transactions if is_revenue(tx))


def cogs_paisa(transactions: list[Transaction]) -> int:
    total = 0
    for tx in transactions:
        if is_revenue(tx):
            total += sum(item.cost_paisa for item in tx.items)
    return total


def expense_paisa(transactions: list[Transaction]) -> int:
    return sum(tx.total_paisa for tx in transactions if tx.type == "expense")


def purchase_paisa(transactions: list[Transaction]) -> int:
    return sum(tx.total_paisa for tx in transactions if tx.type == "purchase")


def profit_paisa(transactions: list[Transaction]) -> int:
    return revenue_paisa(transactions) - cogs_paisa(transactions) - expense_paisa(transactions)


def zero_cost_items(transactions: list[Transaction]) -> int:
    count = 0
    for tx in transactions:
        if not is_revenue(tx):
            continue
        count += sum(1 for item in tx.items if item.cost_paisa == 0)
    return count


def revenue_by_day(transactions: list[Transaction]) -> dict[date, int]:
    buckets: dict[date, int] = defaultdict(int)
    for tx in transactions:
        if is_revenue(tx):
            buckets[tx.occurred_on] += tx.total_paisa
    return buckets


def expense_by_day(transactions: list[Transaction]) -> dict[date, int]:
    buckets: dict[date, int] = defaultdict(int)
    for tx in transactions:
        if tx.type == "expense":
            buckets[tx.occurred_on] += tx.total_paisa
    return buckets


def top_products(transactions: list[Transaction], limit: int = 5) -> list[dict]:
    totals: dict[str, dict] = {}
    for tx in transactions:
        if not is_revenue(tx):
            continue
        for item in tx.items:
            key = item.product_name.casefold()
            row = totals.setdefault(
                key,
                {"name": item.product_name, "quantity_millis": 0, "sales_paisa": 0, "unit": item.unit},
            )
            row["quantity_millis"] += item.quantity_millis
            row["sales_paisa"] += item.line_total_paisa
    ranked = sorted(totals.values(), key=lambda row: (-row["quantity_millis"], -row["sales_paisa"], row["name"]))
    return ranked[:limit]


def outstanding_paisa(db: Session, shop_id: int, customer_id: int | None = None) -> int:
    query = (
        db.query(CreditEntry)
        .join(Transaction, CreditEntry.transaction_id == Transaction.id)
        .filter(
            CreditEntry.shop_id == shop_id,
            CreditEntry.voided.is_(False),
            Transaction.status == "confirmed",
        )
    )
    if customer_id is not None:
        query = query.filter(CreditEntry.customer_id == customer_id)
    total = 0
    for entry in query.all():
        if entry.direction == "given":
            total += entry.amount_paisa
        else:
            total -= entry.amount_paisa
    return total


def outstanding_by_customer(db: Session, shop_id: int) -> dict[int, int]:
    query = (
        db.query(CreditEntry)
        .join(Transaction, CreditEntry.transaction_id == Transaction.id)
        .filter(
            CreditEntry.shop_id == shop_id,
            CreditEntry.voided.is_(False),
            Transaction.status == "confirmed",
        )
    )
    totals: dict[int, int] = defaultdict(int)
    for entry in query.all():
        if entry.direction == "given":
            totals[entry.customer_id] += entry.amount_paisa
        else:
            totals[entry.customer_id] -= entry.amount_paisa
    return totals


def inventory_valuation_paisa(db: Session, shop_id: int) -> int:
    total = 0
    products = db.query(Product).filter(Product.shop_id == shop_id).all()
    for product in products:
        total += (product.stock_millis * product.purchase_price_paisa) // 1000
    return total
