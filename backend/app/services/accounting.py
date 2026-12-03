"""Shop accounting.

Profit = sales revenue - cost of goods sold - operating expenses.

Inventory purchases increase stock. They are not expenses and are not subtracted
again on top of cost of goods sold. Cash udhaar and repayments are not revenue.
"""

import json
from collections import defaultdict
from datetime import date, datetime, timezone

from sqlalchemy import and_, case, func, or_, update
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.errors import AppError
from app.models.entities import CreditEntry, Customer, Product, StockMovement, Transaction, TransactionItem, TransactionRevision

# Paisa and quantity columns. PostgreSQL INTEGER is 32-bit; these must be BIGINT.
MONEY_COLUMNS = (
    ("products", "stock_millis"),
    ("products", "purchase_price_paisa"),
    ("products", "inventory_cost_paisa"),
    ("products", "selling_price_paisa"),
    ("products", "low_stock_millis"),
    ("transactions", "total_paisa"),
    ("transaction_items", "quantity_millis"),
    ("transaction_items", "unit_price_paisa"),
    ("transaction_items", "line_total_paisa"),
    ("transaction_items", "cost_paisa"),
    ("credit_entries", "amount_paisa"),
    ("stock_movements", "delta_millis"),
    ("stock_movements", "cost_delta_paisa"),
)


def bigint_alter_statements() -> list[str]:
    return [f"ALTER TABLE {table} ALTER COLUMN {column} TYPE BIGINT" for table, column in MONEY_COLUMNS]


def load_transactions(
    db: Session,
    shop_id: int,
    start: date | None = None,
    end: date | None = None,
    confirmed_only: bool = True,
    visible_through: date | None = None,
) -> list[Transaction]:
    query = (
        db.query(Transaction)
        .options(selectinload(Transaction.items), joinedload(Transaction.customer))
        .filter(Transaction.shop_id == shop_id)
    )
    if visible_through is not None:
        query = query.filter(
            (Transaction.status == "confirmed")
            | ((Transaction.status == "void") & Transaction.voided_on.is_not(None) & (Transaction.voided_on > visible_through))
        )
    elif confirmed_only:
        query = query.filter(Transaction.status == "confirmed")
    if visible_through is None:
        if start is not None:
            query = query.filter(Transaction.occurred_on >= start)
        if end is not None:
            query = query.filter(Transaction.occurred_on <= end)
        return query.order_by(Transaction.occurred_on.asc(), Transaction.id.asc()).all()

    current_dates = []
    if start is not None:
        current_dates.append(Transaction.occurred_on >= start)
    if end is not None:
        current_dates.append(Transaction.occurred_on <= end)
    revision_filters = [TransactionRevision.shop_id == shop_id, TransactionRevision.replaced_on > visible_through]
    if start is not None:
        revision_filters.append(TransactionRevision.occurred_on >= start)
    if end is not None:
        revision_filters.append(TransactionRevision.occurred_on <= end)
    replaced_ids = db.query(TransactionRevision.transaction_id).filter(*revision_filters)
    if current_dates:
        query = query.filter(or_(and_(*current_dates), Transaction.id.in_(replaced_ids)))
    rows = (
        query.options(selectinload(Transaction.revisions))
        .order_by(Transaction.occurred_on.asc(), Transaction.id.asc())
        .all()
    )
    projected = []
    for tx in rows:
        view = project_transaction(tx, visible_through)
        if start is not None and view.occurred_on < start:
            continue
        if end is not None and view.occurred_on > end:
            continue
        projected.append(view)
    return projected


class _ReportLine:
    def __init__(self, payload: dict) -> None:
        self.product_name = payload["product_name"]
        self.unit = payload["unit"]
        self.quantity_millis = int(payload["quantity_millis"])
        self.line_total_paisa = int(payload["line_total_paisa"])
        self.cost_paisa = int(payload["cost_paisa"])


class _ReportTransaction:
    def __init__(self, tx: Transaction, revision: TransactionRevision, customer: Customer | None) -> None:
        self.id = tx.id
        self.status = tx.status
        self.type = revision.type
        self.total_paisa = int(revision.total_paisa)
        self.occurred_on = revision.occurred_on
        self.description = revision.description
        self.customer = customer if customer is not None and customer.id == revision.customer_id else None
        try:
            payload = json.loads(revision.items_json)
        except json.JSONDecodeError as exc:
            raise AppError("Stored transaction history is unreadable.", 500) from exc
        self.items = [_ReportLine(item) for item in payload]


def project_transaction(tx: Transaction, visible_through: date | None) -> Transaction | _ReportTransaction:
    """Return the version that was current at the end of visible_through.

    A later edit keeps its copied predecessor. The current row is used once the
    edit date has arrived. No missing figure is calculated here.
    """
    if visible_through is None:
        return tx
    later = [revision for revision in tx.revisions if revision.replaced_on > visible_through]
    if not later:
        return tx
    chosen = min(later, key=lambda revision: (revision.replaced_on, revision.id))
    return _ReportTransaction(tx, chosen, tx.customer)


def is_revenue(tx: Transaction) -> bool:
    if tx.status not in {"confirmed", "void"}:
        return False
    if tx.type == "sale":
        return True
    return tx.type == "credit" and len(tx.items) > 0


def _is_refund(tx: Transaction) -> bool:
    return tx.type == "refund" and tx.status in {"confirmed", "void"}


def revenue_paisa(transactions: list[Transaction]) -> int:
    total = 0
    for tx in transactions:
        if is_revenue(tx):
            total += tx.total_paisa
        elif _is_refund(tx):
            total -= tx.total_paisa
    return total


def cogs_paisa(transactions: list[Transaction]) -> int:
    total = 0
    for tx in transactions:
        if is_revenue(tx):
            total += sum(item.cost_paisa for item in tx.items)
        elif _is_refund(tx):
            total -= sum(item.cost_paisa for item in tx.items)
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
        elif _is_refund(tx):
            buckets[tx.occurred_on] -= tx.total_paisa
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


def _credit_is_open(entry: CreditEntry, as_of: date | None) -> bool:
    transaction = entry.transaction
    if as_of is None:
        return (not entry.voided) and transaction.status == "confirmed"
    if entry.occurred_on > as_of:
        return False
    if entry.voided and (entry.voided_on is None or entry.voided_on <= as_of):
        return False
    if transaction.status == "void" and (transaction.voided_on is None or transaction.voided_on <= as_of):
        return False
    return transaction.status in {"confirmed", "void"}


def _signed_credit():
    return case((CreditEntry.direction == "given", CreditEntry.amount_paisa), else_=-CreditEntry.amount_paisa)


def _open_credit_filters(as_of: date | None) -> list:
    """Same inclusion rules as _credit_is_open, expressed for SUM."""
    if as_of is None:
        return [CreditEntry.voided.is_(False), Transaction.status == "confirmed"]
    return [
        CreditEntry.occurred_on <= as_of,
        ~and_(
            CreditEntry.voided.is_(True),
            or_(CreditEntry.voided_on.is_(None), CreditEntry.voided_on <= as_of),
        ),
        ~and_(
            Transaction.status == "void",
            or_(Transaction.voided_on.is_(None), Transaction.voided_on <= as_of),
        ),
        Transaction.status.in_(("confirmed", "void")),
    ]


def _credit_sum_query(db: Session, shop_id: int, customer_id: int | None, as_of: date | None):
    query = (
        db.query(func.coalesce(func.sum(_signed_credit()), 0))
        .select_from(CreditEntry)
        .join(Transaction, CreditEntry.transaction_id == Transaction.id)
        .filter(CreditEntry.shop_id == shop_id, *_open_credit_filters(as_of))
    )
    if customer_id is not None:
        query = query.filter(CreditEntry.customer_id == customer_id)
    return query


def outstanding_paisa(db: Session, shop_id: int, customer_id: int | None = None, as_of: date | None = None) -> int:
    return int(_credit_sum_query(db, shop_id, customer_id, as_of).scalar() or 0)


def outstanding_by_customer(db: Session, shop_id: int, as_of: date | None = None) -> dict[int, int]:
    rows = (
        db.query(CreditEntry.customer_id, func.coalesce(func.sum(_signed_credit()), 0))
        .select_from(CreditEntry)
        .join(Transaction, CreditEntry.transaction_id == Transaction.id)
        .filter(CreditEntry.shop_id == shop_id, *_open_credit_filters(as_of))
        .group_by(CreditEntry.customer_id)
        .all()
    )
    return {int(customer_id): int(total) for customer_id, total in rows}


def inventory_position(db: Session, shop_id: int, as_of: date) -> tuple[int, dict[int, int]]:
    """Sum recorded stock events. Today's pool is not reused for an earlier date."""
    rows = (
        db.query(
            StockMovement.product_id,
            func.coalesce(func.sum(StockMovement.delta_millis), 0),
            func.coalesce(func.sum(StockMovement.cost_delta_paisa), 0),
        )
        .filter(
            StockMovement.shop_id == shop_id,
            StockMovement.occurred_on.is_not(None),
            StockMovement.occurred_on <= as_of,
        )
        .group_by(StockMovement.product_id)
        .all()
    )
    quantities: dict[int, int] = {}
    value = 0
    for product_id, quantity, cost in rows:
        quantities[int(product_id)] = int(quantity)
        value += int(cost)
    return value, quantities


def _visible_transaction_filter(visible_through: date):
    return or_(
        Transaction.status == "confirmed",
        and_(
            Transaction.status == "void",
            Transaction.voided_on.is_not(None),
            Transaction.voided_on > visible_through,
        ),
    )


def revisions_change_report(db: Session, shop_id: int, visible_through: date) -> bool:
    """An edit dated after visible_through still has to be replayed from its snapshot."""
    return (
        db.query(TransactionRevision.id)
        .filter(TransactionRevision.shop_id == shop_id, TransactionRevision.replaced_on > visible_through)
        .first()
        is not None
    )


def _period_filters(shop_id: int, start: date, end: date, visible_through: date) -> list:
    return [
        Transaction.shop_id == shop_id,
        Transaction.occurred_on >= start,
        Transaction.occurred_on <= end,
        _visible_transaction_filter(visible_through),
    ]


def period_figures(db: Session, shop_id: int, start: date, end: date, visible_through: date) -> dict[str, int]:
    """Integer sums for one report window. Used when no later edit rewrites that window."""
    has_items = db.query(TransactionItem.id).filter(TransactionItem.transaction_id == Transaction.id).exists()
    filters = _period_filters(shop_id, start, end, visible_through)
    signed_total = case(
        (Transaction.type == "sale", Transaction.total_paisa),
        (and_(Transaction.type == "credit", has_items), Transaction.total_paisa),
        (Transaction.type == "refund", -Transaction.total_paisa),
        else_=0,
    )
    sales = int(db.query(func.coalesce(func.sum(signed_total), 0)).filter(*filters).scalar() or 0)
    expenses = int(
        db.query(func.coalesce(func.sum(Transaction.total_paisa), 0))
        .filter(*filters, Transaction.type == "expense")
        .scalar()
        or 0
    )
    purchases = int(
        db.query(func.coalesce(func.sum(Transaction.total_paisa), 0))
        .filter(*filters, Transaction.type == "purchase")
        .scalar()
        or 0
    )
    sales_count = int(
        db.query(func.count(Transaction.id))
        .filter(*filters, or_(Transaction.type == "sale", and_(Transaction.type == "credit", has_items)))
        .scalar()
        or 0
    )
    signed_cost = case(
        (Transaction.type.in_(("sale", "credit")), TransactionItem.cost_paisa),
        (Transaction.type == "refund", -TransactionItem.cost_paisa),
        else_=0,
    )
    cogs = int(
        db.query(func.coalesce(func.sum(signed_cost), 0))
        .select_from(Transaction)
        .join(TransactionItem, TransactionItem.transaction_id == Transaction.id)
        .filter(*filters, Transaction.type.in_(("sale", "credit", "refund")))
        .scalar()
        or 0
    )
    zero_cost = int(
        db.query(func.count(TransactionItem.id))
        .select_from(Transaction)
        .join(TransactionItem, TransactionItem.transaction_id == Transaction.id)
        .filter(*filters, Transaction.type.in_(("sale", "credit")), TransactionItem.cost_paisa == 0)
        .scalar()
        or 0
    )
    return {
        "sales_paisa": sales,
        "cogs_paisa": cogs,
        "expenses_paisa": expenses,
        "purchases_paisa": purchases,
        "sales_count": sales_count,
        "zero_cost_items": zero_cost,
    }


def summed_by_day(db: Session, shop_id: int, start: date, end: date, visible_through: date, kind: str) -> dict[date, int]:
    filters = _period_filters(shop_id, start, end, visible_through)
    if kind == "expense":
        rows = (
            db.query(Transaction.occurred_on, func.coalesce(func.sum(Transaction.total_paisa), 0))
            .filter(*filters, Transaction.type == "expense")
            .group_by(Transaction.occurred_on)
            .all()
        )
        return {day: int(total) for day, total in rows}
    has_items = db.query(TransactionItem.id).filter(TransactionItem.transaction_id == Transaction.id).exists()
    signed_total = case(
        (Transaction.type == "sale", Transaction.total_paisa),
        (and_(Transaction.type == "credit", has_items), Transaction.total_paisa),
        (Transaction.type == "refund", -Transaction.total_paisa),
        else_=0,
    )
    rows = (
        db.query(Transaction.occurred_on, func.coalesce(func.sum(signed_total), 0))
        .filter(*filters)
        .group_by(Transaction.occurred_on)
        .all()
    )
    return {day: int(total) for day, total in rows if int(total) != 0}


def aggregated_top_products(db: Session, shop_id: int, start: date, end: date, visible_through: date, limit: int = 5) -> list[dict]:
    filters = _period_filters(shop_id, start, end, visible_through)
    quantity = func.sum(TransactionItem.quantity_millis)
    sales = func.sum(TransactionItem.line_total_paisa)
    rows = (
        db.query(TransactionItem.product_name, TransactionItem.unit, quantity, sales)
        .select_from(Transaction)
        .join(TransactionItem, TransactionItem.transaction_id == Transaction.id)
        .filter(*filters, Transaction.type.in_(("sale", "credit")))
        .group_by(TransactionItem.product_name, TransactionItem.unit)
        .order_by(quantity.desc(), sales.desc(), TransactionItem.product_name.asc())
        .limit(limit)
        .all()
    )
    return [
        {
            "name": name,
            "unit": unit,
            "quantity_millis": int(qty or 0),
            "sales_paisa": int(amount or 0),
        }
        for name, unit, qty, amount in rows
    ]


def lock_product(db: Session, product: Product) -> None:
    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        (
            db.query(Product)
            .filter(Product.id == product.id, Product.shop_id == product.shop_id)
            .with_for_update()
            .populate_existing()
            .one()
        )


def lock_customer(db: Session, shop_id: int, customer_id: int | None) -> None:
    if customer_id is None:
        return
    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        row = (
            db.query(Customer)
            .filter(Customer.id == customer_id, Customer.shop_id == shop_id)
            .with_for_update()
            .one_or_none()
        )
        if row is None:
            raise AppError("Customer not found.", 404)


def apply_product_delta(db: Session, product: Product, stock_delta: int, cost_delta: int) -> bool:
    """Apply stock and cost in one conditional update so the pair cannot go negative."""
    if stock_delta == 0 and cost_delta == 0:
        return True
    lock_product(db, product)
    result = db.execute(
        update(Product)
        .where(
            Product.id == product.id,
            Product.shop_id == product.shop_id,
            Product.stock_millis + stock_delta >= 0,
            Product.inventory_cost_paisa + cost_delta >= 0,
        )
        .values(
            stock_millis=Product.stock_millis + stock_delta,
            inventory_cost_paisa=Product.inventory_cost_paisa + cost_delta,
            updated_at=datetime.now(timezone.utc),
        )
    )
    if result.rowcount != 1:
        return False
    db.refresh(product)
    return True


def unit_cost_total(purchase_price_paisa: int, quantity_millis: int) -> int:
    """Paisa cost of a quantity at a stated unit price, rounded half up."""
    if purchase_price_paisa <= 0 or quantity_millis <= 0:
        return 0
    return (purchase_price_paisa * quantity_millis + 500) // 1000


def allocate_cost_paisa(pool_paisa: int, stock_millis: int, quantity_millis: int) -> int:
    """Take a weighted-average share of the remaining cost pool.

    The last units take whatever paisa remain, so a purchase total is not
    shortened by an early unit-price truncation.
    """
    if pool_paisa <= 0 or quantity_millis <= 0 or stock_millis <= 0:
        return 0
    if quantity_millis >= stock_millis:
        return pool_paisa
    share = (pool_paisa * quantity_millis + stock_millis // 2) // stock_millis
    if share > pool_paisa:
        return pool_paisa
    return share


def inventory_valuation_paisa(db: Session, shop_id: int) -> int:
    products = db.query(Product).filter(Product.shop_id == shop_id).all()
    return sum(product.inventory_cost_paisa for product in products)
