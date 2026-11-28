from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.entities import Customer, Product, Shop, StockMovement, TransactionItem
from app.schemas.dto import CustomerIn, ProductIn, ProductPatch
from app.services.accounting import outstanding_by_customer, outstanding_paisa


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
    )
    db.add(product)
    db.flush()
    if payload.stock_millis:
        db.add(
            StockMovement(
                shop_id=shop.id,
                product_id=product.id,
                delta_millis=payload.stock_millis,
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
    for field in ("purchase_price_paisa", "selling_price_paisa", "low_stock_millis"):
        if field in data and data[field] is not None:
            setattr(product, field, data[field])
    if "stock_millis" in data and data["stock_millis"] is not None and data["stock_millis"] != product.stock_millis:
        delta = data["stock_millis"] - product.stock_millis
        product.stock_millis = data["stock_millis"]
        db.add(
            StockMovement(
                shop_id=shop.id,
                product_id=product.id,
                delta_millis=delta,
                reason="adjustment",
                effective=True,
            )
        )
    product.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(product)
    return product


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


def create_customer(db: Session, shop: Shop, payload: CustomerIn) -> Customer:
    customer = Customer(shop_id=shop.id, name=payload.name.strip(), phone=payload.phone, notes=payload.notes.strip())
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


def update_customer(db: Session, shop_id: int, customer_id: int, payload: CustomerIn) -> Customer:
    customer = get_customer(db, shop_id, customer_id)
    customer.name = payload.name.strip()
    customer.phone = payload.phone
    customer.notes = payload.notes.strip()
    db.commit()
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
