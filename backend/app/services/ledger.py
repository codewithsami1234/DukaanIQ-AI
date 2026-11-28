from datetime import date, datetime, timezone

from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.dates import assert_not_future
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
)
from app.schemas.dto import ItemIn, TransactionIn
from app.services.accounting import outstanding_paisa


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


def _apply_stock(db: Session, shop: Shop, tx: Transaction, product: Product, delta: int, reason: str) -> None:
    if product.stock_millis + delta < 0:
        raise AppError(
            f"Not enough stock for {product.name}. Available {format_qty(product.stock_millis)} {product.unit}, requested {format_qty(abs(delta))}."
        )
    product.stock_millis += delta
    product.updated_at = datetime.now(timezone.utc)
    db.add(
        StockMovement(
            shop_id=shop.id,
            product_id=product.id,
            transaction_id=tx.id,
            delta_millis=delta,
            reason=reason,
            effective=True,
        )
    )


def _reverse_effects(db: Session, shop: Shop, tx: Transaction, clear_items: bool) -> None:
    for movement in list(tx.movements):
        if not movement.effective:
            continue
        product = db.get(Product, movement.product_id)
        if product is None or product.shop_id != shop.id:
            raise AppError("Stock record is inconsistent.", 500)
        restored = product.stock_millis - movement.delta_millis
        if restored < 0:
            raise AppError(f"This change would make {product.name} stock negative.")
        product.stock_millis = restored
        product.updated_at = datetime.now(timezone.utc)
        movement.effective = False
        db.add(
            StockMovement(
                shop_id=shop.id,
                product_id=product.id,
                transaction_id=tx.id,
                delta_millis=-movement.delta_millis,
                reason="reversal",
                effective=False,
                reverses_id=movement.id,
            )
        )
    for entry in tx.credits:
        entry.voided = True
    if clear_items:
        for item in list(tx.items):
            db.delete(item)
    db.flush()


def _materialize(db: Session, shop: Shop, tx: Transaction, payload: TransactionIn) -> None:
    total = _line_total(payload)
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
            cost = (product.purchase_price_paisa * raw.quantity_millis + 500) // 1000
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
            _apply_stock(db, shop, tx, product, -raw.quantity_millis, "sale" if payload.type == "sale" else "credit_sale")
        elif payload.type == "purchase":
            _apply_stock(db, shop, tx, product, raw.quantity_millis, "purchase")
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
                occurred_on=payload.occurred_on,
            )
        )
    elif payload.type == "repayment":
        # Old entries for this transaction are already voided during an edit.
        db.flush()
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
                occurred_on=payload.occurred_on,
            )
        )


def _mark_suggestion(db: Session, shop_id: int, suggestion_id: int | None, transaction_id: int) -> None:
    if suggestion_id is None:
        return
    suggestion = db.get(AISuggestion, suggestion_id)
    if suggestion is None or suggestion.shop_id != shop_id:
        raise AppError("AI suggestion not found.", 404)
    if suggestion.status != "pending":
        raise AppError("This AI suggestion was already confirmed or discarded.", 409)
    suggestion.status = "confirmed"
    suggestion.transaction_id = transaction_id


def create_transaction(db: Session, shop: Shop, payload: TransactionIn) -> Transaction:
    _validate(payload)
    _customer(db, shop.id, payload.customer_id)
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
    _validate(payload)
    _customer(db, shop.id, payload.customer_id)
    _reverse_effects(db, shop, tx, clear_items=True)
    _materialize(db, shop, tx, payload)
    _touch(tx)
    db.commit()
    db.refresh(tx)
    return tx


def void_transaction(db: Session, shop: Shop, transaction_id: int) -> Transaction:
    tx = get_transaction(db, shop.id, transaction_id)
    if tx.status != "confirmed":
        raise AppError("Transaction is already void.", 409)
    _reverse_effects(db, shop, tx, clear_items=False)
    tx.status = "void"
    _touch(tx)
    db.commit()
    db.refresh(tx)
    return tx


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
