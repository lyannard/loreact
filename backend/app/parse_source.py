"""Single-use parser. stdin is the source, stdout is bounded JSON. No app imports."""
import csv
import ctypes
import errno
import io
import json
import os
import posixpath
import re
import sys
import zipfile
from xml.etree import ElementTree as ET

import pypdf


class Invalid(Exception):
    pass


def check(ok, message="This file is malformed or contains unsupported content."):
    if not ok:
        raise Invalid(message)


def sandbox():
    if sys.platform != "linux":
        check(sys.argv[3] == "local", "Production parsing requires Linux isolation.")
        return
    import resource
    for limit, value in [(resource.RLIMIT_AS, 512 << 20), (resource.RLIMIT_CPU, 8),
                         (resource.RLIMIT_FSIZE, 0), (resource.RLIMIT_CORE, 0)]:
        resource.setrlimit(limit, (value, value))
    lib = ctypes.CDLL("libseccomp.so.2")
    lib.seccomp_init.restype = ctypes.c_void_p
    ctx = ctypes.c_void_p(lib.seccomp_init(0x7fff0000))
    if not ctx:
        raise RuntimeError
    # No network, new processes, file writes or access to the parent process.
    for call in ("socket", "socketpair", "connect", "bind", "listen", "sendto", "sendmsg",
                 "clone", "clone3", "fork", "vfork", "execve", "execveat", "ptrace",
                 "process_vm_readv", "process_vm_writev", "io_uring_setup", "open_by_handle_at",
                 "unlink", "unlinkat", "rename", "renameat", "mkdir", "truncate", "mount"):
        nr = lib.seccomp_syscall_resolve_name(call.encode())
        if nr >= 0 and lib.seccomp_rule_add(ctx, 0x50000 | errno.EPERM, nr, 0):
            raise RuntimeError
    if lib.seccomp_load(ctx):
        raise RuntimeError


def clean(value):
    check(len(value) <= 2048, "A cell exceeds 2,048 characters.")
    check(not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffd]", value))
    check(not re.match(r"\s*[=@+-]", value) or re.fullmatch(r"\s*[+-][0-9]+(?:\.[0-9]+)?\s*", value), "Remove formulas or active cell text.")
    return value


def table(name, records):
    check(2 <= len(records) <= 201, "Use one header and 1–200 data rows per table.")
    headers = [v.strip() for v in records[0]["values"]]
    check(2 <= len(headers) <= 100 and all(headers) and max(map(len, headers)) <= 120,
          "Check the delimiter. Use 2–100 named columns with short headers.")
    check(len(set(h.casefold() for h in headers)) == len(headers), "Column headings must be unique.")
    check(len(headers) * len(records) <= 10000, "A table cannot exceed 10,000 cells.")
    for record in records:
        check(len(record["values"]) == len(headers), "Row widths differ. Check the delimiter and headings.")
        for val in record["values"]:
            clean(val)
    return dict(name=name, headers=headers, header=records[0], rows=records[1:])


def csv_table(raw, separator):
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeError:
        raise Invalid("Save the CSV as UTF-8.")
    check(not text.lstrip().startswith(("%PDF-", "PK\x03", "<")), "File content does not match CSV.")
    csv.field_size_limit(2048)
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=separator, strict=True)
    rows = []
    line = 1
    for values in reader:
        if values:
            rows.append(dict(values=values, ref=dict(row=len(rows)+1, line=line, endLine=reader.line_num)))
        line = reader.line_num + 1
        check(len(rows) <= 201, "A file cannot contain more than 200 records.")
    return [table("CSV", rows)]


def xml(data):
    text = data.decode("utf-8-sig")
    check("<!DOCTYPE" not in text.upper() and "<!ENTITY" not in text.upper() and "\x00" not in text)
    root = ET.fromstring(text)
    for item in root.iter():
        item.tag = item.tag.split("}")[-1]
        check(item.tag not in {"f", "formula", "formula1", "formula2", "oleObject", "externalReference",
                               "hyperlink", "mergeCell", "definedName", "encryptedData"},
              "Remove formulas, links, named ranges, merged cells and embedded content.")
        check(item.get("TargetMode", "").lower() != "external")
    return root


def string_value(node):
    return "".join(t.text or "" for t in node.iter("t"))


def workbook(raw):
    check(raw.startswith(b"PK\x03\x04"), "Use an unencrypted XLSX workbook.")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        files = archive.infolist()
        check(len(files) <= 200 and all(f.file_size <= max(1048576, 200*f.compress_size) for f in files) and sum(f.file_size for f in files) <= 50 << 20,
              "Workbook exceeds the expanded archive limit.")
        parts = {}
        names = set()
        for f in files:
            name = f.filename
            check(name.lower() not in names and not f.flag_bits & 1 and
                  f.compress_type in (0, 8) and not name.startswith("/") and
                  not set(name.split("/")) & {".", ".."} and not re.search(r"[:\\%]", name))
            names.add(name.lower())
            if f.is_dir():
                continue
            check(name.endswith((".xml", ".rels")) and
                  not re.search("externalLinks|macrosheet|activeX|embeddings|connections|vba", name, re.I),
                  "Export a plain workbook without macros, links or embedded objects.")
            data = archive.read(f)
            check(b"macroenabled" not in data.lower())
            parts[name] = xml(data)
    rels = {r.get("Id"): r.get("Target") for r in parts["xl/_rels/workbook.xml.rels"]}
    strings = [string_value(x) for x in parts.get("xl/sharedStrings.xml", [])]
    styles = parts.get("xl/styles.xml")
    formats = {} if styles is None else {x.get("numFmtId"): x.get("formatCode") for x in styles.iter("numFmt")}
    xfs = [] if styles is None else styles.findall("./cellXfs/xf")
    sheets = parts["xl/workbook.xml"].findall("./sheets/sheet")
    check(1 <= len(sheets) <= 5, "Use 1–5 worksheets.")
    result = []
    for sheet in sheets:
        check(sheet.get("state", "visible") == "visible", "Remove hidden sheets before uploading.")
        rid = next(v for k, v in sheet.attrib.items() if k.endswith("}id"))
        target = posixpath.join("xl", rels[rid]).lstrip("/")
        check(target.startswith("xl/worksheets/"))
        rows = []
        last = 0
        for row in parts[target].findall("./sheetData/row"):
            number = int(row.get("r"))
            check(last < number <= 1048576 and row.get("hidden") not in ("1", "true"))
            last = number
            values = []
            for cell in row.findall("c"):
                col, n = re.fullmatch(r"([A-Z]{1,2})([0-9]+)", cell.get("r")).groups()
                idx = 0
                for char in col:
                    idx = idx*26 + ord(char)-64
                check(int(n) == number and len(values) < idx <= 100)
                values.extend([""] * (idx-len(values)-1))
                kind = cell.get("t", "n")
                val = cell.findtext("v") or ""
                if kind == "s":
                    check(val.isdigit())
                    val = strings[int(val)]
                elif kind == "inlineStr":
                    val = string_value(cell)
                elif kind == "n" and val:
                    style = int(cell.get("s", "0"))
                    check(style >= 0)
                    fmt = xfs[style].get("numFmtId", "0") if xfs else "0"
                    mask = formats.get(fmt, "")
                    if mask and re.fullmatch("0{2,64}", mask) and val.isdigit():
                        val = val.zfill(len(mask))
                    else:
                        check(fmt in {"0", "1", "2", "3", "4", "49"},
                              "Use plain text or numeric cells without dates, percentages or currency formatting.")
                else:
                    check(kind in ("str", "n"))
                values.append(val)
            if not any(values):
                continue
            if rows:
                values.extend([""] * (len(rows[0]["values"])-len(values)))
            rows.append(dict(values=values, ref=dict(sheet=sheet.get("name"), row=number)))
            check(len(rows) <= 201, "Use at most 200 data rows.")
        if rows:
            result.append(table(sheet.get("name"), rows))
    check(result, "No worksheet contains a table.")
    return result


def pdf_table(raw, separator):
    check(raw.startswith(b"%PDF-"), "The source is not a PDF.")
    pdf = pypdf.PdfReader(io.BytesIO(raw), strict=True)
    check(not pdf.is_encrypted, "Remove PDF encryption.")
    check(1 <= len(pdf.pages) <= 30, "Use a PDF of 1–30 pages.")
    root = pdf.trailer["/Root"]
    check(not any(k in root for k in ("/Names", "/OpenAction", "/AA", "/AcroForm", "/AF")),
          "Export a plain PDF without scripts, attachments or forms.")
    rows = []
    for number, page in enumerate(pdf.pages, 1):
        check(not page.get("/Annots") and "/AA" not in page, "Remove PDF links and annotations.")
        text = page.extract_text() or ""
        check(text.strip(), "Scanned PDFs are unsupported. Use a selectable-text table or CSV.")
        offset = 0
        first = True
        for line in text.splitlines(keepends=True):
            source = line.rstrip("\r\n")
            start, offset = offset, offset + len(line)
            if not source.strip():
                continue
            if separator in source:
                values = next(csv.reader([source], delimiter=separator, strict=True))
            else:
                values = re.split(r"\s{2,}|\s*\|\s*", source.strip())
            check(len(values) >= 2, "Ambiguous PDF columns. Export the table as CSV or XLSX.")
            if not (first and rows and values == rows[0]["values"]):
                rows.append(dict(values=values, ref=dict(page=number, start=start, end=start+len(source),
                                                       text=source)))
            first = False
            check(len(rows) <= 201, "Use at most 200 records.")
    return [table("PDF", rows)]


if __name__ == "__main__":
    try:
        sandbox()
    except Exception:
        sys.exit(78)
    try:
        raw = sys.stdin.buffer.read(10485761)
        kind, sep = sys.argv[1:3]
        if kind == "xlsx":
            sheets = workbook(raw)
        elif kind == "pdf":
            sheets = pdf_table(raw, sep)
        else:
            sheets = csv_table(raw, sep)
        check(sum(len(s["rows"]) for s in sheets) <= 200, "Use at most 200 records across all sheets.")
        check(sum((1+len(s["rows"]))*len(s["headers"]) for s in sheets) <= 10000,
              "Use at most 10,000 cells across all sheets.")
        result = {"sheets": sheets}
        check(len(json.dumps(result, ensure_ascii=False).encode()) <= 4 << 20, "Split this source into smaller files.")
    except Invalid as exc:
        result = {"error": str(exc)}
    except Exception:
        result = {"error": "Could not read this table. Save a plain CSV, XLSX or text PDF."}
    sys.stdout.buffer.write(json.dumps(result, ensure_ascii=False).encode())
