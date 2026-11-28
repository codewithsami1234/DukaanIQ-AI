import csv
import io
from datetime import date, timedelta

from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.dates import assert_not_future, month_bounds, today
from app.core.errors import AppError
from app.core.money import format_paisa, format_qty
from app.models.entities import CreditEntry, Customer, Product, Shop, Transaction
from app.services.accounting import (
    cogs_paisa,
    expense_by_day,
    expense_paisa,
    inventory_valuation_paisa,
    load_transactions,
    outstanding_by_customer,
    outstanding_paisa,
    profit_paisa,
    purchase_paisa,
    revenue_by_day,
    revenue_paisa,
    top_products,
    zero_cost_items,
)


def build_dashboard(db: Session, shop: Shop, as_of: date | None) -> dict:
    current = as_of or today()
    assert_not_future(current)
    day_txs = load_transactions(db, shop.id, current, current)
    week_start = current - timedelta(days=6)
    week_txs = load_transactions(db, shop.id, week_start, current)
    month_start = date(current.year, current.month, 1)
    recent = (
        db.query(Transaction)
        .options(joinedload(Transaction.customer), selectinload(Transaction.items))
        .filter(Transaction.shop_id == shop.id, Transaction.occurred_on <= current)
        .order_by(Transaction.occurred_on.desc(), Transaction.id.desc())
        .limit(8)
        .all()
    )
    sales_today = revenue_paisa(day_txs)
    expenses_today = expense_paisa(day_txs)
    cogs_today = cogs_paisa(day_txs)
    day_buckets = revenue_by_day(week_txs)
    expense_buckets = expense_by_day(week_txs)
    weekly = []
    for offset in range(6, -1, -1):
        day = current - timedelta(days=offset)
        weekly.append(
            {
                "date": day.isoformat(),
                "sales_paisa": day_buckets.get(day, 0),
                "expenses_paisa": expense_buckets.get(day, 0),
            }
        )
    monthly = []
    for offset in range(5, -1, -1):
        month_cursor = _shift_month(month_start, -offset)
        start, end = month_bounds(month_cursor.year, month_cursor.month, current)
        txs = load_transactions(db, shop.id, start, end)
        monthly.append({"month": start.strftime("%Y-%m"), "sales_paisa": revenue_paisa(txs), "expenses_paisa": expense_paisa(txs)})
    products = db.query(Product).filter(Product.shop_id == shop.id).all()
    low = [product for product in products if product.stock_millis <= product.low_stock_millis]
    balances = outstanding_by_customer(db, shop.id)
    names = {customer.id: customer.name for customer in db.query(Customer).filter(Customer.shop_id == shop.id).all()}
    payments = [tx for tx in week_txs if tx.type == "repayment"]
    warning = None
    if zero_cost_items(day_txs):
        warning = "Estimated profit does not subtract cost for products whose purchase price is 0."
    return {
        "as_of": current.isoformat(),
        "currency": shop.currency,
        "sales_paisa": sales_today,
        "expenses_paisa": expenses_today,
        "cogs_paisa": cogs_today,
        "profit_paisa": sales_today - cogs_today - expenses_today,
        "purchases_paisa": purchase_paisa(day_txs),
        "outstanding_paisa": outstanding_paisa(db, shop.id),
        "product_count": len(products),
        "low_stock_count": len(low),
        "sales_count": sum(1 for tx in day_txs if tx.type == "sale" or (tx.type == "credit" and tx.items)),
        "profit_warning": warning,
        "has_any_transactions": db.query(Transaction.id).filter(Transaction.shop_id == shop.id).first() is not None,
        "weekly": weekly,
        "monthly": monthly,
        "recent": [_tx_brief(tx) for tx in recent],
        "top_products": [
            {
                "name": row["name"],
                "quantity_millis": row["quantity_millis"],
                "sales_paisa": row["sales_paisa"],
                "unit": row["unit"],
            }
            for row in top_products(week_txs)
        ],
        "low_stock": [
            {
                "id": product.id,
                "name": product.name,
                "stock_millis": product.stock_millis,
                "low_stock_millis": product.low_stock_millis,
                "unit": product.unit,
            }
            for product in sorted(low, key=lambda item: item.stock_millis)[:6]
        ],
        "payments": [
            {
                "id": tx.id,
                "customer_name": tx.customer.name if tx.customer else "Customer",
                "amount_paisa": tx.total_paisa,
                "occurred_on": tx.occurred_on.isoformat(),
            }
            for tx in payments
        ],
        "credit_customers": [
            {"name": names.get(customer_id, "Customer"), "outstanding_paisa": amount}
            for customer_id, amount in sorted(balances.items(), key=lambda item: -item[1])
            if amount > 0
        ][:5],
    }


def build_report(db: Session, shop: Shop, start: date, end: date, label: str) -> dict:
    txs = load_transactions(db, shop.id, start, end)
    balances = outstanding_by_customer(db, shop.id)
    names = {customer.id: customer.name for customer in db.query(Customer).filter(Customer.shop_id == shop.id).all()}
    expenses = [tx for tx in txs if tx.type == "expense"]
    return {
        "label": label,
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
        "currency": shop.currency,
        "sales_paisa": revenue_paisa(txs),
        "cogs_paisa": cogs_paisa(txs),
        "expenses_paisa": expense_paisa(txs),
        "purchases_paisa": purchase_paisa(txs),
        "profit_paisa": profit_paisa(txs),
        "inventory_valuation_paisa": inventory_valuation_paisa(db, shop.id),
        "outstanding_paisa": outstanding_paisa(db, shop.id),
        "zero_cost_items": zero_cost_items(txs),
        "top_products": top_products(txs),
        "expenses": [
            {"description": tx.description, "occurred_on": tx.occurred_on.isoformat(), "amount_paisa": tx.total_paisa}
            for tx in sorted(expenses, key=lambda item: -item.total_paisa)
        ],
        "credit_summary": [
            {"customer_id": customer_id, "name": names.get(customer_id, "Customer"), "outstanding_paisa": amount}
            for customer_id, amount in sorted(balances.items(), key=lambda item: -item[1])
            if amount != 0
        ],
        "transactions": [_tx_brief(tx) for tx in txs],
    }


def daily_report(db: Session, shop: Shop, day: date | None) -> dict:
    current = day or today()
    assert_not_future(current)
    return build_report(db, shop, current, current, "Daily")


def weekly_report(db: Session, shop: Shop, day: date | None) -> dict:
    end = day or today()
    assert_not_future(end)
    start = end - timedelta(days=6)
    return build_report(db, shop, start, end, "Weekly")


def monthly_report(db: Session, shop: Shop, month: str | None) -> dict:
    if month:
        try:
            year_text, month_text = month.split("-")
            year, month_number = int(year_text), int(month_text)
        except ValueError as exc:
            raise AppError("Month must look like YYYY-MM.") from exc
    else:
        current = today()
        year, month_number = current.year, current.month
    start, end = month_bounds(year, month_number, today())
    return build_report(db, shop, start, end, "Monthly")


def report_csv(report: dict) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["metric", "value_rupees"])
    for key in (
        "sales_paisa",
        "cogs_paisa",
        "expenses_paisa",
        "purchases_paisa",
        "profit_paisa",
        "inventory_valuation_paisa",
        "outstanding_paisa",
    ):
        writer.writerow([key.replace("_paisa", ""), format_paisa(report[key])])
    writer.writerow([])
    writer.writerow(["top_product", "quantity", "sales_rupees"])
    for row in report["top_products"]:
        writer.writerow([row["name"], format_qty(row["quantity_millis"]), format_paisa(row["sales_paisa"])])
    writer.writerow([])
    writer.writerow(["customer", "outstanding_rupees"])
    for row in report["credit_summary"]:
        writer.writerow([row["name"], format_paisa(row["outstanding_paisa"])])
    return buffer.getvalue()


def report_pdf(report: dict) -> bytes:
    lines = [
        f"DukaanIQ AI {report['label']} report",
        f"Period: {report['period_start']} to {report['period_end']}",
        f"Sales: Rs {format_paisa(report['sales_paisa'])}",
        f"Cost of goods: Rs {format_paisa(report['cogs_paisa'])}",
        f"Expenses: Rs {format_paisa(report['expenses_paisa'])}",
        f"Stock purchases (not included in expenses): Rs {format_paisa(report['purchases_paisa'])}",
        f"Estimated profit: Rs {format_paisa(report['profit_paisa'])}",
        f"Inventory valuation: Rs {format_paisa(report['inventory_valuation_paisa'])}",
        f"Outstanding udhaar: Rs {format_paisa(report['outstanding_paisa'])}",
        "Top products:",
    ]
    if report["top_products"]:
        for row in report["top_products"]:
            lines.append(f"- {row['name']}: {format_qty(row['quantity_millis'])} / Rs {format_paisa(row['sales_paisa'])}")
    else:
        lines.append("- None in this period")
    lines.append("Customer credit:")
    if report["credit_summary"]:
        for row in report["credit_summary"]:
            lines.append(f"- {row['name']}: Rs {format_paisa(row['outstanding_paisa'])}")
    else:
        lines.append("- No open balances")
    return _simple_pdf(lines)


def _tx_brief(tx: Transaction) -> dict:
    return {
        "id": tx.id,
        "type": tx.type,
        "status": tx.status,
        "occurred_on": tx.occurred_on.isoformat(),
        "description": tx.description,
        "total_paisa": tx.total_paisa,
        "customer_name": tx.customer.name if tx.customer else None,
    }


def _shift_month(value: date, months: int) -> date:
    index = value.month - 1 + months
    year = value.year + index // 12
    month = index % 12 + 1
    return date(year, month, 1)


def _simple_pdf(lines: list[str]) -> bytes:
    # A small text-only PDF so exports do not need a third-party renderer.
    escaped = [_pdf_escape(line)[:110] for line in lines]
    commands = ["BT", "/F1 12 Tf", "50 800 Td", "16 TL"]
    for line in escaped:
        commands.append(f"({line}) Tj")
        commands.append("T*")
    commands.append("ET")
    stream = "\n".join(commands).encode("latin-1", errors="replace")
    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Count 1 /Kids [3 0 R] >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("ascii") + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(output))
        output.extend(obj)
    xref = len(output)
    output.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(
        f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode("ascii")
    )
    return bytes(output)


def _pdf_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def list_credits(db: Session, shop_id: int, customer_id: int | None, direction: str | None) -> list[CreditEntry]:
    query = (
        db.query(CreditEntry)
        .join(Transaction, CreditEntry.transaction_id == Transaction.id)
        .filter(CreditEntry.shop_id == shop_id, Transaction.status == "confirmed", CreditEntry.voided.is_(False))
    )
    if customer_id is not None:
        query = query.filter(CreditEntry.customer_id == customer_id)
    if direction:
        query = query.filter(CreditEntry.direction == direction)
    return query.order_by(CreditEntry.occurred_on.desc(), CreditEntry.id.desc()).all()
