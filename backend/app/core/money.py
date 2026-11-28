from decimal import Decimal, ROUND_HALF_UP


def rupees_to_paisa(value: Decimal | str | int) -> int:
    amount = value if isinstance(value, Decimal) else Decimal(str(value))
    return int((amount * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def qty_to_millis(value: Decimal | str | int) -> int:
    amount = value if isinstance(value, Decimal) else Decimal(str(value))
    return int((amount * Decimal("1000")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_paisa(paisa: int) -> str:
    sign = "-" if paisa < 0 else ""
    whole, rem = divmod(abs(paisa), 100)
    return f"{sign}{whole}.{rem:02d}"


def format_money(paisa: int, currency: str = "PKR") -> str:
    prefix = "Rs " if currency == "PKR" else f"{currency} "
    return f"{prefix}{format_paisa(paisa)}"


def format_qty(millis: int) -> str:
    sign = "-" if millis < 0 else ""
    whole, frac = divmod(abs(millis), 1000)
    if frac == 0:
        return f"{sign}{whole}"
    return f"{sign}{whole}.{frac:03d}".rstrip("0").rstrip(".")


def paisa_decimal(paisa: int) -> Decimal:
    return Decimal(paisa) / Decimal("100")


def millis_decimal(millis: int) -> Decimal:
    return Decimal(millis) / Decimal("1000")
