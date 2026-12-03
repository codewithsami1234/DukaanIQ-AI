"""Small PDF writer.

Latin text uses the built-in Helvetica font. Urdu and other non-Latin text are
drawn with a TrueType font when one is configured or found on the computer.
Characters are never replaced with question marks. If no suitable font exists,
the export fails with an error instead of dropping the text.
"""

import base64
import struct
import tempfile
from pathlib import Path

from app.core.config import get_settings
from app.core.errors import AppError
from app.fonts.embedded import FONT_BASE64

PAGE_WIDTH = 595
PAGE_HEIGHT = 842
MARGIN = 54
FONT_SIZE = 11
LEADING = 16


_FONT_FILE = "NotoNaskhArabic-Regular.ttf"
_PACKAGE_FONT = Path(__file__).resolve().parents[1] / "fonts" / _FONT_FILE
_PROJECT_FONT = Path(__file__).resolve().parents[2] / "fonts" / _FONT_FILE

_FONT_CANDIDATES = (
    _PACKAGE_FONT,
    _PROJECT_FONT,
    Path.cwd() / "app" / "fonts" / _FONT_FILE,
    Path.cwd() / "fonts" / _FONT_FILE,
    Path("/var/task/app/fonts") / _FONT_FILE,
    Path("/var/task/fonts") / _FONT_FILE,
    Path(r"C:\Windows\Fonts\segoeui.ttf"),
    Path(r"C:\Windows\Fonts\arial.ttf"),
    Path(r"C:\Windows\Fonts\tahoma.ttf"),
    Path(r"C:\Windows\Fonts\calibri.ttf"),
    Path("/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf"),
    Path("/usr/share/fonts/opentype/noto/NotoNaskhArabic-Regular.ttf"),
    Path("/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf"),
    Path("/usr/share/fonts/opentype/noto/NotoSansArabic-Regular.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
)


class UnicodeFont:
    def __init__(self, path: Path, data: bytes, cmap: dict[int, int], advances: dict[int, int], units: int) -> None:
        self.path = path
        self.data = data
        self.cmap = cmap
        self.advances = advances
        self.units = units

    def glyph(self, code: int) -> int:
        return self.cmap.get(code, 0)

    def width(self, glyph: int) -> int:
        return self.advances.get(glyph, self.advances.get(0, 500))


def render_pdf(lines: list[str]) -> bytes:
    cleaned = [_clean_line(line) for line in lines]
    if all(_latin1(line) for line in cleaned):
        return _helvetica_pdf(_wrap_lines(cleaned, _helvetica_width))
    needed = {ord(char) for line in cleaned for char in line if ord(char) > 32}
    font = _load_font(needed)
    if font is None:
        raise AppError(
            "This report contains Urdu or other non-Latin text, and no Unicode font is available. Set PDF_UNICODE_FONT to a TrueType font that includes those characters.",
            400,
        )
    return _unicode_pdf(_wrap_lines(cleaned, lambda text: _unicode_width(text, font)), font)


def _clean_line(line: str) -> str:
    return " ".join(line.replace("\r", " ").replace("\n", " ").split())


def _content_width() -> float:
    return PAGE_WIDTH - (2 * MARGIN)


def _page_capacity() -> int:
    return max(1, int((PAGE_HEIGHT - (2 * MARGIN)) // LEADING))


def _wrap_lines(lines: list[str], measure) -> list[str]:
    limit = _content_width()
    wrapped: list[str] = []
    for line in lines:
        wrapped.extend(_wrap_one(line, measure, limit))
    return wrapped or [""]


def _wrap_one(text: str, measure, limit: float) -> list[str]:
    if text == "":
        return [""]
    if measure(text) <= limit:
        return [text]
    words = text.split(" ")
    rows: list[str] = []
    current = ""
    for word in words:
        if measure(word) > limit:
            if current:
                rows.append(current)
                current = ""
            piece = ""
            for char in word:
                trial = piece + char
                if piece and measure(trial) > limit:
                    rows.append(piece)
                    piece = char
                else:
                    piece = trial
            current = piece
            continue
        trial = word if not current else f"{current} {word}"
        if measure(trial) <= limit:
            current = trial
        else:
            rows.append(current)
            current = word
    if current:
        rows.append(current)
    return rows


def _paginate(lines: list[str]) -> list[list[str]]:
    size = _page_capacity()
    return [lines[index : index + size] for index in range(0, len(lines), size)] or [[""]]


def _helvetica_width(text: str) -> float:
    total = 0.0
    for char in text:
        if char in " ijl.,'":
            total += 0.28
        elif char in "MW@#%&":
            total += 0.85
        else:
            total += 0.56
    return total * FONT_SIZE


def _glyph_advance(font: UnicodeFont, char: str) -> tuple[int, float]:
    glyph = font.glyph(ord(char)) or font.glyph(32) or 0
    points = font.width(glyph) * FONT_SIZE / max(font.units, 1)
    return glyph, max(points, 0.2)


def _unicode_width(text: str, font: UnicodeFont) -> float:
    return sum(_glyph_advance(font, char)[1] for char in text)


def _latin1(value: str) -> bool:
    try:
        value.encode("latin-1")
    except UnicodeEncodeError:
        return False
    return True


def _pdf_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _finish(objects: list[bytes]) -> bytes:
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
    output.extend(f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode("ascii"))
    return bytes(output)


def _line_top(index: int) -> float:
    return PAGE_HEIGHT - MARGIN - FONT_SIZE - (index * LEADING)


def _helvetica_stream(lines: list[str]) -> bytes:
    commands = ["BT", f"/F1 {FONT_SIZE} Tf"]
    for index, line in enumerate(lines):
        y = _line_top(index)
        commands.append(f"1 0 0 1 {MARGIN} {y:.2f} Tm ({_pdf_escape(line)}) Tj")
    commands.append("ET")
    return "\n".join(commands).encode("latin-1")


def _unicode_stream(lines: list[str], font: UnicodeFont) -> bytes:
    commands = ["BT", f"/F1 {FONT_SIZE} Tf"]
    for index, line in enumerate(lines):
        y = _line_top(index)
        actual = (b"\xfe\xff" + line.encode("utf-16-be")).hex().upper()
        commands.append(f"/Span << /ActualText <{actual}> >> BDC")
        cursor = float(MARGIN)
        for char in line:
            glyph, advance = _glyph_advance(font, char)
            commands.append(f"1 0 0 1 {cursor:.2f} {y:.2f} Tm <{glyph:04X}> Tj")
            cursor += advance
        commands.append("EMC")
    commands.append("ET")
    return "\n".join(commands).encode("latin-1")


def _helvetica_pdf(lines: list[str]) -> bytes:
    pages = _paginate(lines)
    font_id = 3 + (len(pages) * 2)
    objects: list[bytes] = [b"", b""]
    kids: list[int] = []
    for stream in (_helvetica_stream(page) for page in pages):
        content_id = len(objects) + 1
        objects.append(f"{content_id} 0 obj << /Length {len(stream)} >> stream\n".encode("ascii") + stream + b"\nendstream endobj\n")
        page_id = len(objects) + 1
        kids.append(page_id)
        objects.append(
            f"{page_id} 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_WIDTH} {PAGE_HEIGHT}] /Contents {content_id} 0 R /Resources << /Font << /F1 {font_id} 0 R >> >> >> endobj\n".encode("ascii")
        )
    objects.append(b"0 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n".replace(b"0 0", f"{font_id} 0".encode("ascii"), 1))
    objects[0] = b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
    kid_refs = " ".join(f"{kid} 0 R" for kid in kids)
    objects[1] = f"2 0 obj << /Type /Pages /Count {len(kids)} /Kids [{kid_refs}] >> endobj\n".encode("ascii")
    return _finish(objects)


def _unicode_pdf(lines: list[str], font: UnicodeFont) -> bytes:
    pages = _paginate(lines)
    first_font = 3 + (len(pages) * 2)
    objects: list[bytes] = [b"", b""]
    kids: list[int] = []
    for stream in (_unicode_stream(page, font) for page in pages):
        content_id = len(objects) + 1
        objects.append(f"{content_id} 0 obj << /Length {len(stream)} >> stream\n".encode("ascii") + stream + b"\nendstream endobj\n")
        page_id = len(objects) + 1
        kids.append(page_id)
        objects.append(
            f"{page_id} 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_WIDTH} {PAGE_HEIGHT}] /Contents {content_id} 0 R /Resources << /Font << /F1 {first_font} 0 R >> >> >> endobj\n".encode("ascii")
        )
    font_name = "ReportUnicode"
    to_unicode = _to_unicode(lines, font)
    descriptors = [
        f"{first_font} 0 obj << /Type /Font /Subtype /Type0 /BaseFont /{font_name} /Encoding /Identity-H /DescendantFonts [{first_font + 1} 0 R] /ToUnicode {first_font + 2} 0 R >> endobj\n",
        f"{first_font + 1} 0 obj << /Type /Font /Subtype /CIDFontType2 /BaseFont /{font_name} /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> /FontDescriptor {first_font + 3} 0 R /CIDToGIDMap /Identity /DW 500 >> endobj\n",
        f"{first_font + 2} 0 obj << /Length {len(to_unicode)} >> stream\n",
    ]
    objects.append(descriptors[0].encode("ascii"))
    objects.append(descriptors[1].encode("ascii"))
    objects.append(descriptors[2].encode("ascii") + to_unicode + b"\nendstream endobj\n")
    objects.append(
        f"{first_font + 3} 0 obj << /Type /FontDescriptor /FontName /{font_name} /Flags 4 /FontBBox [0 -200 1000 900] /ItalicAngle 0 /Ascent 800 /Descent -200 /CapHeight 700 /StemV 80 /FontFile2 {first_font + 4} 0 R >> endobj\n".encode("ascii")
    )
    objects.append(
        f"{first_font + 4} 0 obj << /Length {len(font.data)} /Length1 {len(font.data)} >> stream\n".encode("ascii") + font.data + b"\nendstream endobj\n"
    )
    objects[0] = b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
    kid_refs = " ".join(f"{kid} 0 R" for kid in kids)
    objects[1] = f"2 0 obj << /Type /Pages /Count {len(kids)} /Kids [{kid_refs}] >> endobj\n".encode("ascii")
    return _finish(objects)


def _to_unicode(lines: list[str], font: UnicodeFont) -> bytes:
    pairs: dict[int, str] = {}
    for line in lines:
        for char in line:
            glyph = font.glyph(ord(char)) or font.glyph(32)
            pairs[glyph] = char
    rows = ["<0000> <FFFF>"]
    body = [
        "/CIDInit /ProcSet findresource begin",
        "12 dict begin",
        "begincmap",
        "/CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> def",
        "/CMapName /Adobe-Identity-UCS def",
        "/CMapType 2 def",
        "1 begincodespacerange",
        rows[0],
        "endcodespacerange",
        f"{len(pairs)} beginbfchar",
    ]
    for glyph, char in sorted(pairs.items()):
        body.append(f"<{glyph:04X}> <{char.encode('utf-16-be').hex().upper()}>")
    body.extend(["endbfchar", "endcmap", "CMapName currentdict /CMap defineresource pop", "end", "end"])
    return "\n".join(body).encode("ascii")


_EMBEDDED_FONT_BYTES = base64.b64decode(FONT_BASE64)


def _embedded_font_path() -> Path | None:
    """Serverless hosts keep Python modules, not loose font files."""
    target = Path(tempfile.gettempdir()) / "dukaaniq-NotoNaskhArabic-Regular.ttf"
    if not target.is_file() or target.stat().st_size < 1000:
        target.write_bytes(_EMBEDDED_FONT_BYTES)
    return target


def _font_from_bytes(data: bytes, needed: set[int]) -> UnicodeFont | None:
    try:
        cmap, advances, units = _read_font(data)
    except (struct.error, ValueError):
        return None
    font = UnicodeFont(Path("embedded"), data, cmap, advances, units)
    if needed and all(font.glyph(code) for code in needed):
        return font
    return None


def _load_font(needed: set[int]) -> UnicodeFont | None:
    if _EMBEDDED_FONT_BYTES:
        embedded_font = _font_from_bytes(_EMBEDDED_FONT_BYTES, needed)
        if embedded_font is not None:
            return embedded_font
    configured = get_settings().pdf_unicode_font.strip()
    candidates = [Path(configured)] if configured else []
    embedded = _embedded_font_path()
    if embedded is not None:
        candidates.append(embedded)
    candidates.extend(_FONT_CANDIDATES)
    for path in candidates:
        if not path.is_file():
            continue
        try:
            data = path.read_bytes()
            cmap, advances, units = _read_font(data)
        except (OSError, struct.error, ValueError):
            continue
        font = UnicodeFont(path, data, cmap, advances, units)
        if needed and all(font.glyph(code) for code in needed):
            return font
    return None


def _table(font: bytes, tag: bytes) -> tuple[int, int]:
    count = struct.unpack_from(">H", font, 4)[0]
    for index in range(count):
        name, _checksum, offset, length = struct.unpack_from(">4sIII", font, 12 + index * 16)
        if name == tag:
            return offset, length
    raise ValueError(f"missing {tag!r}")


def _read_font(font: bytes) -> tuple[dict[int, int], dict[int, int], int]:
    head, _head_len = _table(font, b"head")
    units = struct.unpack_from(">H", font, head + 18)[0] or 1000
    cmap_at, _cmap_len = _table(font, b"cmap")
    _version, tables = struct.unpack_from(">HH", font, cmap_at)
    chosen = None
    for index in range(tables):
        platform, encoding, offset = struct.unpack_from(">HHI", font, cmap_at + 4 + index * 8)
        if (platform, encoding) in {(3, 10), (3, 1), (0, 4), (0, 3)}:
            chosen = cmap_at + offset
            if (platform, encoding) == (3, 10):
                break
    if chosen is None:
        raise ValueError("no unicode cmap")
    mapping = _cmap_format(font, chosen)
    hhea, _hhea_len = _table(font, b"hhea")
    metrics = struct.unpack_from(">H", font, hhea + 34)[0]
    hmtx, _hmtx_len = _table(font, b"hmtx")
    advances: dict[int, int] = {}
    for glyph in range(metrics):
        advances[glyph] = struct.unpack_from(">H", font, hmtx + glyph * 4)[0]
    return mapping, advances, units


def _cmap_format(font: bytes, offset: int) -> dict[int, int]:
    fmt = struct.unpack_from(">H", font, offset)[0]
    if fmt == 4:
        return _cmap4(font, offset)
    if fmt == 12:
        return _cmap12(font, offset)
    raise ValueError(f"unsupported cmap {fmt}")


def _cmap4(font: bytes, offset: int) -> dict[int, int]:
    seg_count = struct.unpack_from(">H", font, offset + 6)[0] // 2
    end_at = offset + 14
    ends = list(struct.unpack_from(f">{seg_count}H", font, end_at))
    start_at = end_at + seg_count * 2 + 2
    starts = list(struct.unpack_from(f">{seg_count}H", font, start_at))
    delta_at = start_at + seg_count * 2
    deltas = list(struct.unpack_from(f">{seg_count}h", font, delta_at))
    range_at = delta_at + seg_count * 2
    ranges = list(struct.unpack_from(f">{seg_count}H", font, range_at))
    mapping: dict[int, int] = {}
    for index, (start, end) in enumerate(zip(starts, ends)):
        if start == 0xFFFF and end == 0xFFFF:
            continue
        for code in range(start, end + 1):
            if ranges[index] == 0:
                glyph = (code + deltas[index]) & 0xFFFF
            else:
                glyph_offset = range_at + index * 2 + ranges[index] + (code - start) * 2
                glyph = struct.unpack_from(">H", font, glyph_offset)[0]
                if glyph:
                    glyph = (glyph + deltas[index]) & 0xFFFF
            if glyph:
                mapping[code] = glyph
    return mapping


def _cmap12(font: bytes, offset: int) -> dict[int, int]:
    groups = struct.unpack_from(">I", font, offset + 12)[0]
    mapping: dict[int, int] = {}
    cursor = offset + 16
    for _ in range(groups):
        start, end, glyph = struct.unpack_from(">III", font, cursor)
        cursor += 12
        # Keep the map usable. A full CJK group is not needed for shop reports.
        if end - start > 2000:
            continue
        for code in range(start, end + 1):
            mapping[code] = glyph + (code - start)
    return mapping
