from datetime import date

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_shop
from app.db.session import get_db
from app.models.entities import Shop
from app.services.analytics import daily_report, monthly_report, report_csv, report_pdf, weekly_report

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/daily")
def daily(
    day: date | None = None,
    format: str = "json",
    shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    return _render(daily_report(db, shop, day), format, "daily-report")


@router.get("/weekly")
def weekly(
    day: date | None = None,
    format: str = "json",
    shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    return _render(weekly_report(db, shop, day), format, "weekly-report")


@router.get("/monthly")
def monthly(
    month: str | None = None,
    format: str = "json",
    shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    return _render(monthly_report(db, shop, month), format, "monthly-report")


def _render(report: dict, export_format: str, filename: str):
    if export_format == "json":
        return report
    if export_format == "csv":
        return Response(
            content=report_csv(report),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}.csv"'},
        )
    if export_format == "pdf":
        return Response(
            content=report_pdf(report),
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}.pdf"'},
        )
    from app.core.errors import AppError

    raise AppError("Format must be json, csv, or pdf.")
