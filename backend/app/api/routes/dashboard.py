from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_shop
from app.db.session import get_db
from app.models.entities import Shop
from app.services.analytics import build_dashboard

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/summary")
def summary(as_of: date | None = None, shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    return build_dashboard(db, shop, as_of)
