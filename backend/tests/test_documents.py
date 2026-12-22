"""Exercise registered intake using real file bytes, HTTP routes, restricted workers and database."""
import hashlib
import io
import uuid
from zipfile import ZipFile

import openpyxl
import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from sqlalchemy import select, update

from app import boundaries, source_worker as worker
from app.schema_b03 import sources
from app.schema_b01 import objects, queue
from test_boundaries import runtime
from test_identity import PREFIX, ORIGIN
from test_workspace import User


CSV = b'SKU,Name,Pitch\n0007,"Hex, bolt",\n'
FIELDS = {"sku": 0, "name": 1, "pitch": 2}


def pdf(scan=False):
    writer = PdfWriter()
    page = writer.add_blank_page(600, 800)
    if not scan:
        font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                                 NameObject("/Subtype"): NameObject("/Type1"),
                                 NameObject("/BaseFont"): NameObject("/Helvetica")})
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})
        })
        stream = DecodedStreamObject()
        stream.set_data(b'BT /F1 12 Tf 50 740 Td (SKU,Name,Pitch) Tj 0 -16 Td (0007,"Hex, bolt",) Tj ET')
        page[NameObject("/Contents")] = writer._add_object(stream)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def workbook(formula=False):
    out = io.BytesIO()
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Parts"
    ws.append(["SKU", "Name", "Pitch"])
    ws.append([7, "=A2" if formula else "Hex, bolt", None])
    ws["A2"].number_format = "0000"
    wb.save(out)
    return out.getvalue()


class Intake:
    def __init__(self, system):
        c, self.app, _ = system
        self.owner = User(c, "buyer")
        self.root = self.owner.create() + "/documents"
        self.org = self.root.split("/")[2]

    def post(self, path, body, key=None, status=200):
        self.owner.use()
        response = self.owner.client.post(PREFIX+path, json=body, headers={
            "Origin": ORIGIN, "X-CSRF-Token": self.owner.token,
            "Idempotency-Key": key or uuid.uuid4().hex,
        })
        assert response.status_code == status, response.text
        return response.json()

    def start(self, data, ext="csv", key=None, status=200):
        result = self.post(self.root, dict(name="parts."+ext, mime="", size=len(data),
                           sha256=hashlib.sha256(data).hexdigest()), key, status)
        if status == 200:
            return self.root + "/" + result["id"]

    def put(self, path, data, offset=0, status=200, csrf=None):
        self.owner.use()
        response = self.owner.client.put(PREFIX+path+"/content", params={"offset":offset}, content=data,
            headers={"Origin":ORIGIN, "Content-Type":"application/octet-stream",
                     "X-CSRF-Token":csrf or self.owner.token})
        assert response.status_code == status, response.text

    def process(self):
        with runtime(self.app, "worker") as factory:
            assert worker.process(factory, self.app.state.settings)

    def uploaded(self, data=CSV, ext="csv"):
        path = self.start(data, ext)
        self.put(path, data)
        for _ in range(2):
            assert self.post(path+"/complete", {})["status"] == "quarantined"
        assert "sheets" not in self.owner.get(path).json()
        self.process()
        return path


@pytest.mark.parametrize("kind,data", [("csv",CSV), ("xlsx",workbook()), ("pdf",pdf())])
def test_formats_and_mapping(system, kind, data):
    t = Intake(system)
    path = t.uploaded(data, kind)
    doc = t.owner.get(path).json()
    assert doc["status"] == "ready", doc
    sheet = doc["sheets"][0]
    row = sheet["rows"][0]
    assert row["values"] == ["0007","Hex, bolt",""]
    assert sheet["suggested"] == FIELDS
    if kind == "pdf":
        assert row["ref"]["page"] == 1 and row["ref"]["start"] > 0
    elif kind == "csv":
        assert row["ref"]["line"] == 2
    else:
        assert row["ref"] == dict(sheet="Parts",row=2)
    assert "Hex, bolt" not in t.owner.get(t.root).text
    assert "Hex, bolt" not in t.owner.get(t.root.removesuffix("/documents")).text
    approval = dict(columns=FIELDS, unit="mm", currency="IDR", sheet=0, version=0, confirmed=True)
    endpoint = path+"/approve"
    for bad in [dict(columns={"sku":0,"name":0}),dict(currency="USD"),dict(sheet=2),dict(confirmed=False)]:
        t.post(endpoint, approval | bad, status=422)
    key = uuid.uuid4().hex
    result = t.post(endpoint, approval, key)
    assert t.post(endpoint, approval, key) == result
    t.post(endpoint, approval, status=409)
    t.post(endpoint, approval | dict(version=1,unit="cm"))
    assert t.owner.get(path+"?version=1").json()["mapping"]["unit"] == "mm"
    assert t.owner.get(path).json()["mapping"]["unit"] == "cm"
    t.post(path+"/cancel", {}, status=409)


def test_wrong_bytes_retry_and_isolation(system):
    t = Intake(system)
    key = uuid.uuid4().hex
    path = t.start(CSV, key=key)
    assert path == t.start(CSV, key=key)
    t.start(CSV+b"X", key=key, status=409)
    t.put(path, CSV, status=403, csrf="wrong")
    t.post(path+"/complete", {}, status=409)
    other = User(system[0],"unrelated")
    assert other.get(path).status_code == 404
    t.put(path, b"x"*len(CSV))
    t.put(path, CSV, status=409)
    assert t.post(path+"/complete", {})["status"] == "rejected"
    with t.app.state.db_factory() as db:
        boundaries.bind(db,t.owner.id,t.org)
        assert not db.scalar(select(objects.c.id))
        assert not db.scalar(select(sources.c.quarantine))
        assert not db.scalar(select(queue.c.id).where(queue.c.topic=="source.scan"))


def test_interrupt_cancel_expiry(system):
    t = Intake(system)
    data = b"x" * (1048576+8)
    path = t.start(data, "pdf")
    t.put(path, data[:1048576])
    t.put(path, data[:1048576])
    t.post(path+"/complete",{},status=409)
    t.put(path, data[1048576:],1048576)
    t.post(path+"/complete",{})
    t.post(path+"/cancel",{})
    t.process()
    assert t.owner.get(path).json()["status"] == "cancelled"
    path = t.start(CSV)
    with t.app.state.db_factory.begin() as db:
        boundaries.bind(db,t.owner.id,t.org)
        db.execute(update(sources).where(sources.c.org==t.org).values(expires=0))
    t.process()
    assert t.owner.get(path).json()["status"] == "expired"


def test_scanner_unavailable(system, monkeypatch):
    t = Intake(system)
    monkeypatch.setattr(worker,"scan",lambda *_: (_ for _ in ()).throw(OSError()))
    monkeypatch.setattr(worker,"parse",lambda *_:pytest.fail("Unscanned bytes reached parser"))
    path = t.uploaded()
    assert t.owner.get(path).json()["status"] == "quarantined"


def test_reject_malformed():
    blob = io.BytesIO()
    with ZipFile(blob,"w") as archive:
        archive.writestr("../outside.xml","x")
    for data,kind in [(blob.getvalue(),"xlsx"), (workbook(True),"xlsx"), (pdf(True),"pdf"),
                      (b'x,X\n1,2',"csv"), (b'SKU,name\n'+b'0001,a\n'*201,"csv"),
                      (b'bad,header\n\xff,1',"csv"), (b'SKU,name\n1,=A1',"csv")]:
        assert "error" in worker.parse(data,kind,",",False)


def test_private_export_reservation(system):
    from app.schema_b03 import exports

    t = Intake(system)
    path = t.uploaded()
    doc = path.split("/")[-1]
    t.post(path+"/approve", dict(columns=FIELDS, unit="mm", currency="IDR", sheet=0,
                                 version=0, confirmed=True))
    with t.app.state.db_factory.begin() as db:
        boundaries.bind(db, t.owner.id, t.org)
        key = boundaries.reserve_object(db, t.org, len(CSV), hashlib.sha256(CSV).hexdigest())
    with runtime(t.app, "worker") as factory, factory.begin() as db:
        boundaries.bind(db, "", t.org)
        with pytest.raises(ValueError):
            worker.store_export(db, t.app.state.settings, t.org, key, doc, 1, b"wrong")
        worker.store_export(db, t.app.state.settings, t.org, key, doc, 1, CSV)
        stored = db.scalar(select(exports.c.payload).where(exports.c.id == key))
        assert CSV not in stored and worker.codec(t.app.state.settings).decrypt(stored) == CSV


def test_duplicate_sku_and_multiline(system):
    t = Intake(system)
    path = t.uploaded(b'SKU,Name,Pitch\n0001,"Line\ntwo",3.1100\n0001,Other,\n')
    first = t.owner.get(path).json()["sheets"][0]["rows"][0]
    assert first["ref"]["endLine"] == 3
    assert first["values"] == ["0001", "Line\ntwo", "3.1100"]
    failure = t.post(path+"/approve", dict(columns=FIELDS, unit="mm", currency="IDR", sheet=0,
                                           version=0, confirmed=True), status=422)
    assert "Duplicate SKU" in failure["message"]


def test_scanner_protocol(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    config = SimpleNamespace(clamd_host="scanner", clamd_port=3310, app_env="production")
    for answer, expected in [(b"stream: OK\0", True), (b"stream: Test FOUND\0", False),
                             (b"stream: OK", None), (b"stream: ERROR\0", None)]:
        sock = MagicMock()
        sock.makefile.side_effect = [io.BytesIO(b"ClamAV 1.4/123\0"), io.BytesIO(answer)]
        monkeypatch.setattr(worker.socket, "create_connection", lambda *a, **kw: sock)
        sock.__enter__.return_value = sock
        if expected is None:
            with pytest.raises(OSError):
                worker.scan(CSV, config)
        else:
            assert worker.scan(CSV, config)[0] is expected
        assert [args.args[0] for args in sock.sendall.call_args_list] == [
            b"zVERSION\0", b"zINSTREAM\0", len(CSV).to_bytes(4, "big") + CSV, bytes(4)]


def test_encrypted_pdf_and_oversized_archive():
    import zipfile
    writer = PdfWriter()
    writer.add_blank_page(600, 800)
    writer.encrypt("test")
    out = io.BytesIO()
    writer.write(out)
    assert "encryption" in worker.parse(out.getvalue(), "pdf", ",", False)["error"]
    out = io.BytesIO()
    with ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("xl/sheet.xml", b"x" * 2000000)
    assert "archive limit" in worker.parse(out.getvalue(), "xlsx", ",", False)["error"]
