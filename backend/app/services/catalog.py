from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.dates import today
from app.core.errors import AppError
from app.models.entities import Customer, Product, Shop, StockMovement, TransactionItem
from app.schemas.dto import CustomerIn, ProductIn, ProductPatch
from app.services.accounting import allocate_cost_paisa, apply_product_delta, outstanding_by_customer, outstanding_paisa, unit_cost_total


def list_products(db: Session, shop_id: int, query_text: str | None, low_stock_only: bool) -> list[Product]:
    query = db.query(Product).filter(Product.shop_id == shop_id)
    if query_text:
        like = f"%{query_text.strip()}%"
        query = query.filter(Product.name.ilike(like) | Product.category.ilike(like))
    products = query.order_by(Product.name.asc()).all()
    if low_stock_only:
        products = [product for product in products if product.stock_millis <= product.low_stock_millis]
    return products


def create_product(db: Session, shop: Shop, payload: ProductIn) -> Product:
    name = payload.name.strip()
    existing = db.query(Product).filter(Product.shop_id == shop.id, Product.name.ilike(name)).one_or_none()
    if existing:
        raise AppError("A product with this name already exists.", 409)
    product = Product(
        shop_id=shop.id,
        name=name,
        category=payload.category.strip(),
        unit=payload.unit.strip(),
        stock_millis=payload.stock_millis,
        purchase_price_paisa=payload.purchase_price_paisa,
        selling_price_paisa=payload.selling_price_paisa,
        low_stock_millis=payload.low_stock_millis,
        inventory_cost_paisa=unit_cost_total(payload.purchase_price_paisa, payload.stock_millis),
    )
    db.add(product)
    db.flush()
    opening_cost = product.inventory_cost_paisa
    if payload.stock_millis or opening_cost:
        db.add(
            StockMovement(
                shop_id=shop.id,
                product_id=product.id,
                delta_millis=payload.stock_millis,
                cost_delta_paisa=opening_cost,
                occurred_on=today(),
                reason="opening",
                effective=True,
            )
        )
    db.commit()
    db.refresh(product)
    return product


def update_product(db: Session, shop: Shop, product_id: int, payload: ProductPatch) -> Product:
    product = get_product(db, shop.id, product_id)
    data = payload.model_dump(exclude_unset=True)
    if "name" in data:
        name = data["name"].strip()
        clash = (
            db.query(Product)
            .filter(Product.shop_id == shop.id, Product.name.ilike(name), Product.id != product.id)
            .one_or_none()
        )
        if clash:
            raise AppError("A product with this name already exists.", 409)
        product.name = name
    for field in ("category", "unit"):
        if field in data and data[field] is not None:
            setattr(product, field, data[field].strip())
    price_before = product.purchase_price_paisa
    stock_before = product.stock_millis
    cost_before = product.inventory_cost_paisa
    for field in ("purchase_price_paisa", "selling_price_paisa", "low_stock_millis"):
        if field in data and data[field] is not None:
            setattr(product, field, data[field])
    new_price = product.purchase_price_paisa
    new_selling = product.selling_price_paisa
    new_low = product.low_stock_millis
    new_stock = stock_before if "stock_millis" not in data or data["stock_millis"] is None else data["stock_millis"]
    if product.purchase_price_paisa != price_before:
        new_cost = unit_cost_total(product.purchase_price_paisa, new_stock)
        reason = "revalue"
    elif new_stock != stock_before:
        new_cost = _cost_after_count_change(cost_before, stock_before, new_stock, product.purchase_price_paisa)
        reason = "adjustment"
    else:
        new_cost = cost_before
        reason = "adjustment"
    stock_delta = new_stock - stock_before
    cost_delta = new_cost - cost_before
    if stock_delta or cost_delta:
        if not apply_product_delta(db, product, stock_delta, cost_delta):
            raise AppError("This change would make the remaining inventory cost negative.")
        product.purchase_price_paisa = new_price
        product.selling_price_paisa = new_selling
        product.low_stock_millis = new_low
        db.add(
            StockMovement(
                shop_id=shop.id,
                product_id=product.id,
                delta_millis=stock_delta,
                cost_delta_paisa=cost_delta,
                occurred_on=today(),
                reason=reason,
                effective=True,
            )
        )
    product.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(product)
    return product


def _cost_after_count_change(cost_before: int, stock_before: int, stock_after: int, purchase_price_paisa: int) -> int:
    """Cost pool after a quantity correction that does not change the unit price."""
    if stock_after <= 0:
        return 0
    if stock_after > stock_before:
        return cost_before + unit_cost_total(purchase_price_paisa, stock_after - stock_before)
    removed = allocate_cost_paisa(cost_before, stock_before, stock_before - stock_after)
    return cost_before - removed


def delete_product(db: Session, shop_id: int, product_id: int) -> None:
    product = get_product(db, shop_id, product_id)
    used = db.query(TransactionItem).filter(TransactionItem.product_id == product.id).count()
    if used:
        raise AppError("This product is used in transactions and cannot be deleted.", 409)
    db.query(StockMovement).filter(StockMovement.product_id == product.id).delete()
    db.delete(product)
    db.commit()


def get_product(db: Session, shop_id: int, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None or product.shop_id != shop_id:
        raise AppError("Product not found.", 404)
    return product


def list_movements(db: Session, shop_id: int, product_id: int) -> list[StockMovement]:
    get_product(db, shop_id, product_id)
    return (
        db.query(StockMovement)
        .filter(StockMovement.shop_id == shop_id, StockMovement.product_id == product_id)
        .order_by(StockMovement.id.desc())
        .all()
    )


def _customer_match(customer: Customer) -> dict:
    return {"id": customer.id, "name": customer.name, "phone": customer.phone}


def _same_name_customers(db: Session, shop_id: int, name: str, exclude_id: int | None = None) -> list[Customer]:
    folded = name.casefold()
    escaped = name.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    rows = db.query(Customer).filter(Customer.shop_id == shop_id, Customer.name.ilike(escaped, escape="\\")).all()
    return [row for row in rows if row.id != exclude_id and row.name.strip().casefold() == folded]


def _reject_duplicate_customer(db: Session, shop_id: int, payload: CustomerIn, exclude_id: int | None = None) -> None:
    """Warn on a repeated name. A shared phone can still belong to a different person."""
    matches = _same_name_customers(db, shop_id, payload.name.strip(), exclude_id)
    if matches and not payload.confirm_duplicate:
        raise AppError(
            "A customer with this name already exists in this shop. Confirm if this is a different person.",
            409,
            extra={"matches": [_customer_match(row) for row in matches]},
        )


def create_customer(db: Session, shop: Shop, payload: CustomerIn) -> Customer:
    _reject_duplicate_customer(db, shop.id, payload)
    customer = Customer(shop_id=shop.id, name=payload.name.strip(), phone=payload.phone, notes=payload.notes.strip())
    db.add(customer)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError(
            "This phone number is already saved for a customer in this shop.",
            409,
        ) from None
    db.refresh(customer)
    return customer


def update_customer(db: Session, shop_id: int, customer_id: int, payload: CustomerIn) -> Customer:
    customer = get_customer(db, shop_id, customer_id)
    _reject_duplicate_customer(db, shop_id, payload, exclude_id=customer.id)
    customer.name = payload.name.strip()
    customer.phone = payload.phone
    customer.notes = payload.notes.strip()
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError("This phone number is already saved for a customer in this shop.", 409) from None
    db.refresh(customer)
    return customer


def delete_customer(db: Session, shop_id: int, customer_id: int) -> None:
    customer = get_customer(db, shop_id, customer_id)
    if customer.transactions:
        raise AppError("This customer has transactions and cannot be deleted.", 409)
    db.delete(customer)
    db.commit()


def get_customer(db: Session, shop_id: int, customer_id: int) -> Customer:
    customer = db.get(Customer, customer_id)
    if customer is None or customer.shop_id != shop_id:
        raise AppError("Customer not found.", 404)
    return customer


def list_customers(db: Session, shop_id: int, query_text: str | None) -> list[tuple[Customer, int]]:
    query = db.query(Customer).filter(Customer.shop_id == shop_id)
    if query_text:
        like = f"%{query_text.strip()}%"
        query = query.filter(Customer.name.ilike(like) | Customer.phone.ilike(like))
    customers = query.order_by(Customer.name.asc()).all()
    balances = outstanding_by_customer(db, shop_id)
    return [(customer, balances.get(customer.id, 0)) for customer in customers]


def customer_balance(db: Session, shop_id: int, customer_id: int) -> int:
    get_customer(db, shop_id, customer_id)
    return outstanding_paisa(db, shop_id, customer_id)
