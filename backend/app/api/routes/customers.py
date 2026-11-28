from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload, selectinload

from app.api.deps import get_current_shop
from app.api.presenters import customer_out, transaction_out
from app.db.session import get_db
from app.models.entities import CreditEntry, Shop, Transaction
from app.schemas.dto import CustomerIn
from app.services.catalog import (
    create_customer,
    customer_balance,
    delete_customer,
    get_customer,
    list_customers,
    update_customer,
)

router = APIRouter(prefix="/api/customers", tags=["customers"])


@router.post("", status_code=201)
def create(payload: CustomerIn, shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    customer = create_customer(db, shop, payload)
    return customer_out(customer, 0)


@router.get("")
def listing(q: str | None = None, shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    rows = list_customers(db, shop.id, q)
    return {"items": [customer_out(customer, balance) for customer, balance in rows], "total": len(rows)}


@router.get("/{customer_id}")
def detail(customer_id: int, shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    customer = get_customer(db, shop.id, customer_id)
    balance = customer_balance(db, shop.id, customer_id)
    transactions = (
        db.query(Transaction)
        .options(selectinload(Transaction.items), joinedload(Transaction.customer))
        .filter(Transaction.shop_id == shop.id, Transaction.customer_id == customer.id)
        .order_by(Transaction.occurred_on.desc(), Transaction.id.desc())
        .all()
    )
    ledger = _ledger(db, shop.id, customer.id)
    return {"customer": customer_out(customer, balance), "transactions": [transaction_out(tx) for tx in transactions], "ledger": ledger}


@router.patch("/{customer_id}")
def patch(customer_id: int, payload: CustomerIn, shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    customer = update_customer(db, shop.id, customer_id, payload)
    return customer_out(customer, customer_balance(db, shop.id, customer.id))


@router.delete("/{customer_id}")
def remove(customer_id: int, shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    delete_customer(db, shop.id, customer_id)
    return {"deleted": True}


@router.get("/{customer_id}/ledger")
def ledger(customer_id: int, shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    get_customer(db, shop.id, customer_id)
    rows = _ledger(db, shop.id, customer_id)
    outstanding = rows[-1]["balance_paisa"] if rows else 0
    return {"customer_id": customer_id, "outstanding_paisa": outstanding, "entries": rows}


def _ledger(db: Session, shop_id: int, customer_id: int) -> list[dict]:
    entries = (
        db.query(CreditEntry)
        .join(Transaction, CreditEntry.transaction_id == Transaction.id)
        .filter(
            CreditEntry.shop_id == shop_id,
            CreditEntry.customer_id == customer_id,
            CreditEntry.voided.is_(False),
            Transaction.status == "confirmed",
        )
        .order_by(CreditEntry.occurred_on.asc(), CreditEntry.id.asc())
        .all()
    )
    balance = 0
    rows = []
    for entry in entries:
        if entry.direction == "given":
            balance += entry.amount_paisa
        else:
            balance -= entry.amount_paisa
        rows.append(
            {
                "id": entry.id,
                "direction": entry.direction,
                "amount_paisa": entry.amount_paisa,
                "note": entry.note,
                "occurred_on": entry.occurred_on,
                "transaction_id": entry.transaction_id,
                "voided": entry.voided,
                "balance_paisa": balance,
            }
        )
    return rows
