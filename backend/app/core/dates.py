from datetime import date, datetime, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.config import get_settings
from app.core.errors import AppError

PAKISTAN = timezone(timedelta(hours=5))


def zone() -> tzinfo:
    try:
        return ZoneInfo(get_settings().app_timezone)
    except ZoneInfoNotFoundError:
        return PAKISTAN


def business_date(moment: datetime | None = None) -> date:
    """Calendar date in the shop timezone. Naive moments are treated as UTC."""
    if moment is None:
        moment = datetime.now(timezone.utc)
    elif moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(zone()).date()


def today() -> date:
    return business_date()


def assert_not_future(value: date) -> None:
    current = today()
    if value > current:
        raise AppError("Date cannot be in the future.")
    if value.year < 2000:
        raise AppError("Date is too far in the past.")


def shift_month(value: date, months: int) -> date:
    month_index = value.month - 1 + months
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    return date(year, month, 1)


def month_bounds(year: int, month: int, as_of: date | None = None) -> tuple[date, date]:
    if month < 1 or month > 12:
        raise AppError("Month must be between 1 and 12.")
    start = date(year, month, 1)
    if month == 12:
        next_month = date(year + 1, 1, 1)
    else:
        next_month = date(year, month + 1, 1)
    end = next_month - timedelta(days=1)
    current = as_of or today()
    assert_not_future(start)
    if start > current:
        raise AppError("Date cannot be in the future.")
    if end > current:
        end = current
    return start, end
