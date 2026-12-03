from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.db.migrate import schema_problems
from app.db.session import get_db

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict:
    db.execute(text("SELECT 1"))
    return {"status": "ok", "service": "dukaanIQ", "database": "ok"}


@router.get("/ready")
def ready(db: Session = Depends(get_db)) -> dict:
    db.execute(text("SELECT 1"))
    if schema_problems(db.connection()):
        raise AppError(
            "Database schema is not ready. Run python -m app.db.migrate before serving this API.",
            503,
        )
    return {"status": "ready", "database": "ok"}
