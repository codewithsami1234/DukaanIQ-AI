from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_shop
from app.api.presenters import credit_out
from app.db.session import get_db
from app.models.entities import CreditEntry, Shop
from app.schemas.dto import CreditIn, TransactionIn
from app.services.analytics import list_credits
from app.services.ledger import create_transaction

router = APIRouter(tags=["credits"])


@router.post("/api/credits", status_code=201)
def create(payload: CreditIn, shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    tx_type = "credit" if payload.direction == "given" else "repayment"
    tx = create_transaction(
        db,
        shop,
        TransactionIn(
            type=tx_type,
            customer_id=payload.customer_id,
            occurred_on=payload.occurred_on,
            description=payload.note,
            amount_paisa=payload.amount_paisa,
        ),
    )
    entry = (
        db.query(CreditEntry)
        .options(joinedload(CreditEntry.customer))
        .filter(CreditEntry.transaction_id == tx.id, CreditEntry.voided.is_(False))
        .one()
    )
    return credit_out(entry)


@router.get("/api/credits")
def listing(
    customer_id: int | None = None,
    direction: str | None = None,
    shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
) -> dict:
    if direction and direction not in {"given", "repayment"}:
        from app.core.errors import AppError

        raise AppError("Unknown credit direction.")
    entries = (
        db.query(CreditEntry)
        .options(joinedload(CreditEntry.customer))
        .filter(CreditEntry.id.in_([row.id for row in list_credits(db, shop.id, customer_id, direction)] or [-1]))
        .all()
    )
    ordered = sorted(entries, key=lambda entry: (entry.occurred_on, entry.id), reverse=True)
    return {"items": [credit_out(entry) for entry in ordered], "total": len(ordered)}
