"""Generate a bounded workbook, CSV or JSON from an accepted version."""

import csv
import io
import json
import re
import unicodedata
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

from .rule_engine import FIELDS

MIME = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "csv": "text/csv; charset=utf-8",
    "json": "application/json",
}
COLUMNS = (
    "recordId",
    "sourceRow",
    *FIELDS,
    "unitCost",
    "unit",
    "currency",
    "digital",
    "physical",
    "evidence",
    "version",
    "manifest",
)
NUMERIC = {
    "sourceRow",
    "diameter",
    "length",
    "pitch",
    "cost",
    "pack",
    "unitCost",
    "digital",
    "physical",
    "version",
}


def safe(value):
    s = str(value)
    normalized = unicodedata.normalize("NFKC", s)
    leading = next(
        (
            c
            for c in normalized
            if not c.isspace() and unicodedata.category(c) not in ("Cc", "Cf")
        ),
        "",
    )
    if leading in ("=", "+", "-", "@") or s.startswith(("\r", "\n", "\t")):
        return "'" + s
    return s


def workbook(rows):
    types = "http://schemas.openxmlformats.org/package/2006/content-types"
    office = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel = "http://schemas.openxmlformats.org/package/2006/relationships"

    def relationship(kind, target):
        return f'<Relationships xmlns="{rel}"><Relationship Id="rId1" Type="{office}/{kind}" Target="{target}"/></Relationships>'

    def cell(value, col, n):
        s = str(value)
        address = chr(65 + col) + str(n)
        if (
            n > 1
            and COLUMNS[col] in NUMERIC
            and re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", s)
            and len(s.replace(".", "")) <= 15
        ):
            return f'<c r="{address}" t="n"><v>{s}</v></c>'
        s = re.sub(r"_x([0-9a-fA-F]{4})_", r"_x005F_x\1_", s)
        s = escape(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", s))
        return f'<c r="{address}" t="inlineStr"><is><t xml:space="preserve">{s}</t></is></c>'

    data = "".join(
        f'<row r="{n}">' + "".join(cell(x, i, n) for i, x in enumerate(row)) + "</row>"
        for n, row in enumerate(rows, 1)
    )
    buf = io.BytesIO()
    with ZipFile(buf, "w", ZIP_DEFLATED) as z:
        z.writestr(
            "[Content_Types].xml",
            f'<Types xmlns="{types}"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
        )
        z.writestr("_rels/.rels", relationship("officeDocument", "xl/workbook.xml"))
        z.writestr(
            "xl/workbook.xml",
            f'<workbook xmlns="{main}" xmlns:r="{office}"><sheets><sheet name="Accepted" sheetId="1" r:id="rId1"/></sheets></workbook>',
        )
        z.writestr(
            "xl/_rels/workbook.xml.rels",
            relationship("worksheet", "worksheets/sheet1.xml"),
        )
        z.writestr(
            "xl/worksheets/sheet1.xml",
            f'<worksheet xmlns="{main}"><sheetData>{data}</sheetData></worksheet>',
        )
    return buf.getvalue()


def render(fmt, manifest, checksum, records):
    if fmt == "json":
        return json.dumps(
            {"manifest": manifest, "digest": checksum, "records": records},
            ensure_ascii=False,
        ).encode()
    rows = [COLUMNS]
    for r in records:
        ref = r["evidence"]
        data = dict(
            r["values"],
            recordId=r["id"],
            sourceRow=r["row"],
            unit="mm",
            currency="IDR",
            evidence=json.dumps(ref, ensure_ascii=False),
            version=manifest["version"],
            manifest=checksum,
            digital=ref.get("digital", ""),
            physical=ref.get("physical", ""),
        )
        rows.append([data.get(k, "") for k in COLUMNS])
    if fmt == "xlsx":
        return workbook(rows)
    buf = io.StringIO(newline="")
    csv.writer(buf, quoting=csv.QUOTE_ALL).writerows(
        [safe(v) for v in row] for row in rows
    )
    return buf.getvalue().encode("utf-8-sig")
