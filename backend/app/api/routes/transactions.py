from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_shop
from app.api.presenters import transaction_out
from app.db.session import get_db
from app.models.entities import Shop
from app.schemas.dto import RefundIn, TransactionIn
from app.services.ledger import create_transaction, get_transaction, list_transactions, refund_sale, update_transaction, void_transaction

router = APIRouter(prefix="/api/transactions", tags=["transactions"])


@router.post("", status_code=201)
def create(payload: TransactionIn, shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    tx = create_transaction(db, shop, payload)
    return transaction_out(get_transaction(db, shop.id, tx.id))


@router.get("")
def listing(
    page: int = 1,
    page_size: int = 20,
    type: str | None = None,
    status: str | None = None,
    q: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
) -> dict:
    if type and type not in {"sale", "expense", "purchase", "credit", "repayment", "refund"}:
        from app.core.errors import AppError

        raise AppError("Unknown transaction type.")
    items, total = list_transactions(
        db,
        shop.id,
        page=page,
        page_size=page_size,
        type_filter=type,
        status=status,
        query_text=q,
        date_from=date_from,
        date_to=date_to,
    )
    return {"items": [transaction_out(item) for item in items], "total": total, "page": page, "page_size": page_size}


@router.post("/{transaction_id}/refund", status_code=201)
def refund(transaction_id: int, payload: RefundIn, shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    tx = refund_sale(db, shop, transaction_id, payload)
    return transaction_out(get_transaction(db, shop.id, tx.id))


@router.get("/{transaction_id}")
def detail(transaction_id: int, shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    return transaction_out(get_transaction(db, shop.id, transaction_id))


@router.patch("/{transaction_id}")
def patch(transaction_id: int, payload: TransactionIn, shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    update_transaction(db, shop, transaction_id, payload)
    return transaction_out(get_transaction(db, shop.id, transaction_id))


@router.delete("/{transaction_id}")
def remove(transaction_id: int, shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    tx = void_transaction(db, shop, transaction_id)
    return {"id": tx.id, "status": tx.status}
