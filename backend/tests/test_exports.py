import csv
from io import StringIO

from app.core.errors import AppError
from app.services.analytics import report_csv
from app.services.pdf_export import render_pdf


def _report() -> dict:
    return {
        "label": "Daily",
        "period_start": "2026-12-03",
        "period_end": "2026-12-03",
        "sales_paisa": 3_000_000_000,
        "cogs_paisa": 0,
        "expenses_paisa": 150,
        "purchases_paisa": 0,
        "profit_paisa": 3_000_000_000,
        "inventory_valuation_paisa": 0,
        "outstanding_paisa": 2500,
        "top_products": [{"name": "=HYPERLINK(\"http://evil\")", "quantity_millis": 1000, "sales_paisa": 3_000_000_000, "unit": "kg"}],
        "credit_summary": [{"name": "علی", "outstanding_paisa": 2500}],
        "expenses": [{"occurred_on": "2026-12-03", "description": "Rent, \"shop\"\nline", "amount_paisa": 150}],
    }


def test_linux_font_paths_are_search_candidates():
    from app.services.pdf_export import _FONT_CANDIDATES

    rendered = "\n".join(path.as_posix() for path in _FONT_CANDIDATES)
    assert rendered.endswith("usr/share/fonts/truetype/dejavu/DejaVuSans.ttf") or "usr/share/fonts/truetype/dejavu/DejaVuSans.ttf" in rendered
    assert "NotoNaskhArabic-Regular.ttf" in rendered
    assert "NotoSansArabic-Regular.ttf" in rendered


def test_csv_preserves_unicode_money_and_neutralizes_formulas():
    text = report_csv(_report())
    assert text.startswith("\ufeff")
    rows = list(csv.reader(StringIO(text.lstrip("\ufeff"))))
    assert ["sales", "30000000.00"] in rows
    assert ["period_start", "period_end"] in rows
    assert ["'2026-12-03", "'2026-12-03"] in rows
    product = next(row for row in rows if row and row[0].startswith("'=HYPERLINK"))
    assert product[2] == "30000000.00"
    assert ["علی", "25.00"] in rows
    expense = next(row for row in rows if row and row[0] == "'2026-12-03" and len(row) == 3)
    assert expense[1] == "Rent, \"shop\"\nline"
    assert expense[2] == "1.50"


def test_pdf_keeps_unicode_and_amounts_or_fails_clearly(monkeypatch):
    lines = ["Sales: Rs 30000000.00", "Customer: علی", "Note: a, \"quote\""]
    try:
        pdf = render_pdf(lines)
    except AppError as exc:
        assert exc.status_code == 400
        assert "Unicode font" in exc.message
        return
    assert pdf.startswith(b"%PDF")
    assert "علی".encode("utf-16-be").hex().upper().encode("ascii") in pdf
    assert "30000000.00".encode("utf-16-be").hex().upper().encode("ascii") in pdf
    assert b"?" not in pdf.split(b"stream", 1)[0]

    monkeypatch.setattr("app.services.pdf_export._FONT_CANDIDATES", ())
    monkeypatch.setattr("app.services.pdf_export._EMBEDDED_FONT_BYTES", b"")
    monkeypatch.setattr("app.services.pdf_export._embedded_font_path", lambda: None)
    monkeypatch.setattr("app.services.pdf_export.get_settings", lambda: type("S", (), {"pdf_unicode_font": ""})())
    try:
        render_pdf(["علی"])
    except AppError as exc:
        assert "no Unicode font" in exc.message
    else:
        raise AssertionError("A missing font must not produce a PDF that drops the text.")


def test_long_pdf_breaks_pages_inside_the_margins():
    lines = [f"Line {index:02d} " + ("shop " * 30) for index in range(80)]
    lines.append("LAST-MARKER")
    pdf = render_pdf(lines)
    assert pdf.startswith(b"%PDF")
    count = int(pdf.split(b"/Count ", 1)[1].split(b" ", 1)[0])
    assert count >= 2
    assert b"LAST-MARKER" in pdf
    positions = []
    for piece in pdf.split(b" Tm"):
        head = piece[-24:]
        if b"1 0 0 1 " not in head:
            continue
        numbers = head.split(b"1 0 0 1 ")[-1].split()
        if len(numbers) >= 2:
            positions.append((float(numbers[0]), float(numbers[1])))
    assert positions
    assert min(x for x, _y in positions) >= 54
    assert max(x for x, _y in positions) <= 595 - 54
    assert min(y for _x, y in positions) >= 54
