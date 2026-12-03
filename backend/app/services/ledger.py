import json
from collections import defaultdict
from datetime import date, datetime, timezone

from sqlalchemy import update
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.dates import assert_not_future, today
from app.core.errors import AppError
from app.core.money import format_qty
from app.models.entities import (
    AISuggestion,
    CreditEntry,
    Customer,
    Product,
    Shop,
    StockMovement,
    Transaction,
    TransactionItem,
    TransactionRevision,
)
from app.schemas.dto import ItemIn, RefundIn, TransactionIn
from app.services.accounting import (
    allocate_cost_paisa,
    apply_product_delta,
    lock_customer,
    lock_product,
    outstanding_paisa,
)


def _touch(tx: Transaction) -> None:
    tx.updated_at = datetime.now(timezone.utc)


def _customer(db: Session, shop_id: int, customer_id: int | None) -> Customer | None:
    if customer_id is None:
        return None
    customer = db.get(Customer, customer_id)
    if customer is None or customer.shop_id != shop_id:
        raise AppError("Customer not found.", 404)
    return customer


def _product(db: Session, shop_id: int, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None or product.shop_id != shop_id:
        raise AppError("Product not found.", 404)
    return product


def _line_total(payload: TransactionIn) -> int:
    if payload.items:
        return sum(item.line_total_paisa for item in payload.items)
    if payload.amount_paisa is None:
        raise AppError("Amount is required.")
    return payload.amount_paisa


def _validate(payload: TransactionIn) -> None:
    assert_not_future(payload.occurred_on)
    if payload.type in {"sale", "purchase"} and not payload.items:
        raise AppError("Add at least one product line.")
    if payload.type in {"credit", "repayment"} and payload.customer_id is None:
        raise AppError("Choose a customer for udhaar or a repayment.")
    if payload.type in {"expense", "repayment", "credit"} and not payload.items and payload.amount_paisa is None:
        raise AppError("Amount is required.")
    if payload.type == "credit" and payload.items and payload.amount_paisa not in (None, sum(i.line_total_paisa for i in payload.items)):
        raise AppError("Credit total does not match the item lines.")
    for item in payload.items:
        if payload.type in {"sale", "purchase", "credit"} and item.product_id is None:
            raise AppError(f"Select a saved product for {item.product_name or 'this line'} before confirming.")


def _apply_stock(
    db: Session,
    shop: Shop,
    tx: Transaction,
    product: Product,
    delta: int,
    cost_delta: int,
    reason: str,
    occurred_on,
) -> None:
    if not apply_product_delta(db, product, delta, cost_delta):
        db.refresh(product)
        if product.stock_millis + delta < 0:
            raise AppError(
                f"Not enough stock for {product.name}. Available {format_qty(product.stock_millis)} {product.unit}, requested {format_qty(abs(delta))}."
            )
        raise AppError("This change would make the remaining inventory cost negative.")
    db.add(
        StockMovement(
            shop_id=shop.id,
            product_id=product.id,
            transaction_id=tx.id,
            delta_millis=delta,
            cost_delta_paisa=cost_delta,
            occurred_on=occurred_on,
            reason=reason,
            effective=True,
        )
    )


def _reverse_effects(db: Session, shop: Shop, tx: Transaction, clear_items: bool, *, supersede: bool) -> None:
    business_day = today()
    for movement in list(tx.movements):
        if not movement.effective:
            continue
        product = db.get(Product, movement.product_id)
        if product is None or product.shop_id != shop.id:
            raise AppError("Stock record is inconsistent.", 500)
        stock_delta = -movement.delta_millis
        cost_delta = -(movement.cost_delta_paisa or 0)
        reversal_day = movement.occurred_on if supersede and movement.occurred_on is not None else business_day
        if not apply_product_delta(db, product, stock_delta, cost_delta):
            db.refresh(product)
            if product.stock_millis + stock_delta < 0:
                raise AppError(f"This change would make {product.name} stock negative.")
            raise AppError("This change would make the remaining inventory cost negative.")
        movement.effective = False
        db.add(
            StockMovement(
                shop_id=shop.id,
                product_id=product.id,
                transaction_id=tx.id,
                delta_millis=stock_delta,
                cost_delta_paisa=cost_delta,
                occurred_on=reversal_day,
                reason="reversal",
                effective=False,
                reverses_id=movement.id,
            )
        )
    for entry in tx.credits:
        if entry.voided:
            continue
        entry.voided = True
        # An edit replaces the entry on its own date. A void stops it from the void date onward.
        entry.voided_on = entry.occurred_on if supersede else business_day
    if clear_items:
        for item in list(tx.items):
            db.delete(item)
    db.flush()


def _scaled_historical_cost(cost_paisa: int, old_quantity: int, new_quantity: int) -> int:
    """Apply the original line's unit cost to a new quantity. Paisa stay integers."""
    if new_quantity == old_quantity:
        return cost_paisa
    return (cost_paisa * new_quantity + old_quantity // 2) // old_quantity


def _same_unit_cost(lines: list[tuple[int, int]]) -> bool:
    first_qty, first_cost = lines[0]
    return all(first_cost * qty == cost * first_qty for qty, cost in lines[1:])


def _historical_sale_costs(tx: Transaction, payload: TransactionIn) -> dict[int, tuple[int, int]]:
    """Map product id to one original (quantity_millis, cost_paisa) snapshot.

    The edit payload has no line id. A product that appears once, or several times
    at the same unit cost, can be repriced from that snapshot. Two different costs
    for one product cannot be paired without guessing, so the edit is rejected.
    """
    if tx.type not in {"sale", "credit"} or payload.type not in {"sale", "credit"}:
        return {}
    prior: dict[int, list[tuple[int, int]]] = {}
    for item in tx.items:
        if item.product_id is None:
            continue
        prior.setdefault(item.product_id, []).append((item.quantity_millis, item.cost_paisa))
    incoming_counts: dict[int, int] = {}
    for raw in payload.items:
        if raw.product_id is None:
            continue
        incoming_counts[raw.product_id] = incoming_counts.get(raw.product_id, 0) + 1
    preserved: dict[int, tuple[int, int]] = {}
    for product_id, count in incoming_counts.items():
        rows = prior.get(product_id)
        if not rows:
            continue
        if _same_unit_cost(rows) and count == len(rows):
            preserved[product_id] = rows[0]
            continue
        raise AppError(
            "This sale has more than one line for the same product, so the original cost cannot be kept safely."
        )
    return preserved


def _record_revision(db: Session, tx: Transaction, replaced_on: date) -> None:
    """Copy the stored transaction before an edit overwrites it."""
    items = [
        {
            "product_id": item.product_id,
            "product_name": item.product_name,
            "unit": item.unit,
            "quantity_millis": item.quantity_millis,
            "line_total_paisa": item.line_total_paisa,
            "cost_paisa": item.cost_paisa,
        }
        for item in tx.items
    ]
    db.add(
        TransactionRevision(
            shop_id=tx.shop_id,
            transaction_id=tx.id,
            replaced_on=replaced_on,
            occurred_on=tx.occurred_on,
            type=tx.type,
            total_paisa=tx.total_paisa,
            customer_id=tx.customer_id,
            description=tx.description,
            items_json=json.dumps(items),
        )
    )
    db.flush()


def _materialize(
    db: Session,
    shop: Shop,
    tx: Transaction,
    payload: TransactionIn,
    historical_costs: dict[int, tuple[int, int]] | None = None,
    effect_on: date | None = None,
) -> None:
    total = _line_total(payload)
    posted_on = effect_on or payload.occurred_on
    tx.total_paisa = total
    tx.type = payload.type
    tx.customer_id = payload.customer_id
    tx.occurred_on = payload.occurred_on
    tx.description = payload.description.strip()
    if not tx.description:
        names = ", ".join(item.product_name for item in payload.items if item.product_name)
        tx.description = f"{payload.type.title()}: {names}" if names else payload.type.title()

    for raw in payload.items:
        product = _product(db, shop.id, raw.product_id) if raw.product_id is not None else None
        name = product.name if product is not None else raw.product_name.strip()
        if not name:
            raise AppError("Product name is required.")
        unit_price = (raw.line_total_paisa * 1000) // raw.quantity_millis
        cost = 0
        if product is not None and payload.type in {"sale", "credit"}:
            lock_product(db, product)
            db.refresh(product)
            kept = None if historical_costs is None else historical_costs.get(product.id)
            if kept is None:
                cost = allocate_cost_paisa(product.inventory_cost_paisa, product.stock_millis, raw.quantity_millis)
            else:
                cost = _scaled_historical_cost(kept[1], kept[0], raw.quantity_millis)
            if cost > product.inventory_cost_paisa:
                raise AppError("This change would make the remaining inventory cost negative.")
        db.add(
            TransactionItem(
                transaction=tx,
                product_id=product.id if product else None,
                product_name=name,
                unit=product.unit if product else raw.unit,
                quantity_millis=raw.quantity_millis,
                unit_price_paisa=unit_price,
                line_total_paisa=raw.line_total_paisa,
                cost_paisa=cost,
            )
        )
        if product is None:
            continue
        if payload.type in {"sale", "credit"}:
            _apply_stock(
                db,
                shop,
                tx,
                product,
                -raw.quantity_millis,
                -cost,
                "sale" if payload.type == "sale" else "credit_sale",
                posted_on,
            )
        elif payload.type == "purchase":
            _apply_stock(db, shop, tx, product, raw.quantity_millis, raw.line_total_paisa, "purchase", posted_on)
            product.purchase_price_paisa = unit_price

    if payload.type == "credit":
        db.add(
            CreditEntry(
                shop_id=shop.id,
                customer_id=payload.customer_id,
                transaction=tx,
                direction="given",
                amount_paisa=total,
                note=tx.description[:300],
                occurred_on=posted_on,
            )
        )
    elif payload.type == "repayment":
        # Old entries for this transaction are already voided during an edit.
        db.flush()
        lock_customer(db, shop.id, payload.customer_id)
        balance = outstanding_paisa(db, shop.id, payload.customer_id)
        if total > balance:
            raise AppError("Repayment is larger than the outstanding udhaar.")
        db.add(
            CreditEntry(
                shop_id=shop.id,
                customer_id=payload.customer_id,
                transaction=tx,
                direction="repayment",
                amount_paisa=total,
                note=tx.description[:300],
                occurred_on=posted_on,
            )
        )


def _credit_removal_deltas(tx: Transaction) -> dict[int, int]:
    """Outstanding change, in paisa, from dropping this transaction's active credit rows."""
    deltas: dict[int, int] = {}
    for entry in tx.credits:
        if entry.voided:
            continue
        change = -entry.amount_paisa if entry.direction == "given" else entry.amount_paisa
        deltas[entry.customer_id] = deltas.get(entry.customer_id, 0) + change
    return deltas


def _assert_credit_change_keeps_udhaar_non_negative(
    db: Session,
    shop_id: int,
    tx: Transaction,
    *,
    new_type: str | None,
    new_customer_id: int | None,
    new_total: int,
) -> None:
    """Reject a credit edit or void whose resulting outstanding would be below zero.

    Repayment rows on other transactions are left as they are. The check reads the
    current ledger and raises before those rows, stock, or this credit are modified.
    """
    if tx.type != "credit":
        return
    deltas = _credit_removal_deltas(tx)
    if new_type == "credit" and new_customer_id is not None:
        deltas[new_customer_id] = deltas.get(new_customer_id, 0) + new_total
    elif new_type == "repayment" and new_customer_id is not None:
        deltas[new_customer_id] = deltas.get(new_customer_id, 0) - new_total
    for customer_id, delta in deltas.items():
        if delta >= 0:
            continue
        projected = outstanding_paisa(db, shop_id, customer_id) + delta
        if projected < 0:
            raise AppError(
                "This change would make the outstanding udhaar negative. Repayments already recorded are larger than the credit that would remain."
            )


def _mark_suggestion(db: Session, shop_id: int, suggestion_id: int | None, transaction_id: int) -> None:
    if suggestion_id is None:
        return
    result = db.execute(
        update(AISuggestion)
        .where(
            AISuggestion.id == suggestion_id,
            AISuggestion.shop_id == shop_id,
            AISuggestion.status == "pending",
        )
        .values(status="confirmed", transaction_id=transaction_id)
    )
    if result.rowcount == 1:
        return
    suggestion = db.get(AISuggestion, suggestion_id)
    if suggestion is None or suggestion.shop_id != shop_id:
        raise AppError("AI suggestion not found.", 404)
    raise AppError("This AI suggestion was already confirmed or discarded.", 409)


def create_transaction(db: Session, shop: Shop, payload: TransactionIn) -> Transaction:
    _validate(payload)
    _customer(db, shop.id, payload.customer_id)
    if payload.suggestion_id is not None:
        from app.services.assistant import posted_suggestion_is_grounded

        posted_suggestion_is_grounded(db, shop.id, payload.suggestion_id, payload)
    if payload.type in {"credit", "repayment"}:
        lock_customer(db, shop.id, payload.customer_id)
    tx = Transaction(
        shop_id=shop.id,
        type=payload.type,
        status="confirmed",
        occurred_on=payload.occurred_on,
        description=payload.description.strip(),
        total_paisa=0,
        customer_id=payload.customer_id,
    )
    db.add(tx)
    db.flush()
    _materialize(db, shop, tx, payload)
    _mark_suggestion(db, shop.id, payload.suggestion_id, tx.id)
    db.commit()
    db.refresh(tx)
    return tx


def update_transaction(db: Session, shop: Shop, transaction_id: int, payload: TransactionIn) -> Transaction:
    tx = get_transaction(db, shop.id, transaction_id)
    if tx.status != "confirmed":
        raise AppError("Voided transactions cannot be edited.", 409)
    _assert_sale_has_no_refund(db, tx)
    _validate(payload)
    _customer(db, shop.id, payload.customer_id)
    if payload.type in {"credit", "repayment"} or tx.type == "credit":
        lock_customer(db, shop.id, payload.customer_id or tx.customer_id)
    _assert_credit_change_keeps_udhaar_non_negative(
        db,
        shop.id,
        tx,
        new_type=payload.type,
        new_customer_id=payload.customer_id,
        new_total=_line_total(payload),
    )
    historical_costs = _historical_sale_costs(tx, payload)
    edit_day = today()
    _record_revision(db, tx, edit_day)
    # The previous effects stay on their original dates. This edit posts on the edit day.
    _reverse_effects(db, shop, tx, clear_items=True, supersede=False)
    _materialize(db, shop, tx, payload, historical_costs, effect_on=edit_day)
    _touch(tx)
    db.commit()
    db.refresh(tx)
    return tx


def void_transaction(db: Session, shop: Shop, transaction_id: int) -> Transaction:
    tx = get_transaction(db, shop.id, transaction_id)
    if tx.status != "confirmed":
        raise AppError("Transaction is already void.", 409)
    _assert_sale_has_no_refund(db, tx)
    _assert_credit_change_keeps_udhaar_non_negative(
        db,
        shop.id,
        tx,
        new_type=None,
        new_customer_id=None,
        new_total=0,
    )
    _reverse_effects(db, shop, tx, clear_items=False, supersede=False)
    tx.status = "void"
    tx.voided_on = today()
    _touch(tx)
    db.commit()
    db.refresh(tx)
    return tx


def _assert_sale_has_no_refund(db: Session, tx: Transaction) -> None:
    if tx.type not in {"sale", "credit"}:
        return
    refund = (
        db.query(Transaction.id)
        .filter(
            Transaction.shop_id == tx.shop_id,
            Transaction.refund_of_id == tx.id,
            Transaction.type == "refund",
            Transaction.status == "confirmed",
        )
        .first()
    )
    if refund is not None:
        raise AppError("This sale has a refund, so it cannot be edited or voided.", 409)


def _lock_sale(db: Session, tx: Transaction) -> None:
    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        (
            db.query(Transaction)
            .filter(Transaction.id == tx.id, Transaction.shop_id == tx.shop_id)
            .with_for_update()
            .populate_existing()
            .one()
        )


def refund_sale(db: Session, shop: Shop, transaction_id: int, payload: RefundIn) -> Transaction:
    """Record a refund as its own transaction. The original sale row is not rewritten."""
    original = get_transaction(db, shop.id, transaction_id)
    _lock_sale(db, original)
    if original.type not in {"sale", "credit"} or original.refund_of_id is not None:
        raise AppError("Only a confirmed sale can be refunded.")
    if original.status != "confirmed":
        raise AppError("Only a confirmed sale can be refunded.", 409)
    if payload.occurred_on < original.occurred_on:
        raise AppError("A refund cannot be dated before the sale.")
    assert_not_future(payload.occurred_on)

    prior = (
        db.query(TransactionItem)
        .join(Transaction, TransactionItem.transaction_id == Transaction.id)
        .filter(
            Transaction.shop_id == shop.id,
            Transaction.refund_of_id == original.id,
            Transaction.type == "refund",
            Transaction.status == "confirmed",
        )
        .all()
    )
    refunded_qty: dict[int, int] = defaultdict(int)
    refunded_money: dict[int, int] = defaultdict(int)
    for item in prior:
        if item.source_item_id is None:
            continue
        refunded_qty[item.source_item_id] += item.quantity_millis
        refunded_money[item.source_item_id] += item.line_total_paisa

    originals = {item.id: item for item in original.items}
    seen: set[int] = set()
    prepared = []
    total = 0
    for line in payload.lines:
        if line.item_id in seen:
            raise AppError("Each sale line can appear only once in a refund.")
        seen.add(line.item_id)
        source = originals.get(line.item_id)
        if source is None:
            raise AppError("That product line is not part of this sale.")
        remaining_qty = source.quantity_millis - refunded_qty[source.id]
        remaining_money = source.line_total_paisa - refunded_money[source.id]
        if line.quantity_millis > remaining_qty or line.line_total_paisa > remaining_money:
            raise AppError("This refund is larger than the amount still available on the sale.")
        if line.restore_stock and source.product_id is None:
            raise AppError("Returned stock needs a saved product.")
        cost = _scaled_historical_cost(source.cost_paisa, source.quantity_millis, line.quantity_millis) if line.restore_stock else 0
        prepared.append((source, line, cost))
        total += line.line_total_paisa
    if total > original.total_paisa - sum(refunded_money.values()):
        raise AppError("This refund is larger than the amount still available on the sale.")

    if original.type == "credit":
        lock_customer(db, shop.id, original.customer_id)
        if total > outstanding_paisa(db, shop.id, original.customer_id):
            raise AppError(
                "This change would make the outstanding udhaar negative. Repayments already recorded are larger than the credit that would remain."
            )

    refund = Transaction(
        shop_id=shop.id,
        customer_id=original.customer_id if original.type == "credit" else None,
        type="refund",
        status="confirmed",
        occurred_on=payload.occurred_on,
        description=payload.description.strip() or f"Refund of sale {original.id}",
        total_paisa=total,
        refund_of_id=original.id,
    )
    db.add(refund)
    db.flush()
    for source, line, cost in prepared:
        db.add(
            TransactionItem(
                transaction=refund,
                product_id=source.product_id,
                product_name=source.product_name,
                unit=source.unit,
                quantity_millis=line.quantity_millis,
                unit_price_paisa=(line.line_total_paisa * 1000) // line.quantity_millis,
                line_total_paisa=line.line_total_paisa,
                cost_paisa=cost,
                source_item_id=source.id,
                restore_stock=line.restore_stock,
            )
        )
        if line.restore_stock and source.product_id is not None:
            product = _product(db, shop.id, source.product_id)
            _apply_stock(db, shop, refund, product, line.quantity_millis, cost, "refund", payload.occurred_on)
    if original.type == "credit" and original.customer_id is not None:
        db.add(
            CreditEntry(
                shop_id=shop.id,
                customer_id=original.customer_id,
                transaction=refund,
                direction="refund",
                amount_paisa=total,
                note=refund.description[:300],
                occurred_on=payload.occurred_on,
            )
        )
    db.commit()
    db.refresh(refund)
    return refund


def get_transaction(db: Session, shop_id: int, transaction_id: int) -> Transaction:
    tx = (
        db.query(Transaction)
        .options(selectinload(Transaction.items), selectinload(Transaction.credits), joinedload(Transaction.customer), selectinload(Transaction.movements))
        .filter(Transaction.id == transaction_id, Transaction.shop_id == shop_id)
        .one_or_none()
    )
    if tx is None:
        raise AppError("Transaction not found.", 404)
    return tx


def list_transactions(
    db: Session,
    shop_id: int,
    *,
    page: int,
    page_size: int,
    type_filter: str | None,
    status: str | None,
    query_text: str | None,
    date_from: date | None,
    date_to: date | None,
) -> tuple[list[Transaction], int]:
    query = db.query(Transaction).filter(Transaction.shop_id == shop_id)
    if type_filter:
        query = query.filter(Transaction.type == type_filter)
    if status:
        query = query.filter(Transaction.status == status)
    else:
        query = query.filter(Transaction.status == "confirmed")
    if date_from:
        query = query.filter(Transaction.occurred_on >= date_from)
    if date_to:
        query = query.filter(Transaction.occurred_on <= date_to)
    if query_text:
        like = f"%{query_text.strip().lower()}%"
        customer_ids = [
            row[0]
            for row in db.query(Customer.id).filter(Customer.shop_id == shop_id, Customer.name.ilike(like)).all()
        ]
        item_tx_ids = [
            row[0]
            for row in db.query(TransactionItem.transaction_id)
            .join(Transaction, TransactionItem.transaction_id == Transaction.id)
            .filter(Transaction.shop_id == shop_id, TransactionItem.product_name.ilike(like))
            .all()
        ]
        query = query.filter(
            Transaction.description.ilike(like)
            | Transaction.customer_id.in_(customer_ids or [-1])
            | Transaction.id.in_(item_tx_ids or [-1])
        )
    total = query.count()
    page = max(page, 1)
    page_size = min(max(page_size, 1), 100)
    items = (
        query.options(selectinload(Transaction.items), joinedload(Transaction.customer))
        .order_by(Transaction.occurred_on.desc(), Transaction.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return items, total
