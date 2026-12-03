from app.models.entities import CreditEntry, Customer, Product, Shop, StockMovement, Transaction, User


def user_out(user: User) -> dict:
    return {"id": user.id, "email": user.email, "created_at": user.created_at}


def shop_out(shop: Shop) -> dict:
    return {
        "id": shop.id,
        "name": shop.name,
        "owner_name": shop.owner_name,
        "phone": shop.phone,
        "category": shop.category,
        "currency": shop.currency,
    }


def product_out(product: Product) -> dict:
    return {
        "id": product.id,
        "name": product.name,
        "category": product.category,
        "unit": product.unit,
        "stock_millis": product.stock_millis,
        "purchase_price_paisa": product.purchase_price_paisa,
        "selling_price_paisa": product.selling_price_paisa,
        "low_stock_millis": product.low_stock_millis,
        "low_stock": product.stock_millis <= product.low_stock_millis,
        "created_at": product.created_at,
    }


def movement_out(movement: StockMovement) -> dict:
    return {
        "id": movement.id,
        "delta_millis": movement.delta_millis,
        "reason": movement.reason,
        "effective": movement.effective,
        "transaction_id": movement.transaction_id,
        "created_at": movement.created_at,
    }


def customer_out(customer: Customer, outstanding: int) -> dict:
    return {
        "id": customer.id,
        "name": customer.name,
        "phone": customer.phone,
        "notes": customer.notes,
        "outstanding_paisa": outstanding,
        "created_at": customer.created_at,
    }


def transaction_out(tx: Transaction) -> dict:
    return {
        "id": tx.id,
        "type": tx.type,
        "status": tx.status,
        "customer_id": tx.customer_id,
        "customer_name": tx.customer.name if tx.customer else None,
        "occurred_on": tx.occurred_on,
        "description": tx.description,
        "total_paisa": tx.total_paisa,
        "refund_of_id": tx.refund_of_id,
        "items": [
            {
                "id": item.id,
                "product_id": item.product_id,
                "product_name": item.product_name,
                "unit": item.unit,
                "quantity_millis": item.quantity_millis,
                "unit_price_paisa": item.unit_price_paisa,
                "line_total_paisa": item.line_total_paisa,
                "cost_paisa": item.cost_paisa,
            }
            for item in tx.items
        ],
        "created_at": tx.created_at,
    }


def credit_out(entry: CreditEntry) -> dict:
    return {
        "id": entry.id,
        "customer_id": entry.customer_id,
        "customer_name": entry.customer.name if entry.customer else "",
        "transaction_id": entry.transaction_id,
        "direction": entry.direction,
        "amount_paisa": entry.amount_paisa,
        "note": entry.note,
        "occurred_on": entry.occurred_on,
        "voided": entry.voided,
    }
