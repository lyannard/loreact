"""Closed, deterministic job tools. No prompt, network or payment capabilities."""

import hashlib
import json
import re
import subprocess
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal, localcontext
from uuid import UUID, uuid5

from sqlalchemy import select

from . import boundaries as bounds
from . import dispatch, source_worker
from .intake import digest
from .rule_engine import ENGINE, FIELDS, Rule, evaluate, identity, norm
from .schema_b03 import maps, sources
from .schema_b05 import jobs
from .schema_b06 import runs
from .workspace import now

BATCH = 20


def check(flag):
    if not flag:
        raise ValueError("Evidence could not be verified")


def seal(cipher, data):
    return cipher.encrypt(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    )


def record_id(job, index):
    return str(uuid5(UUID(job), str(index)))


def read_source(factory, job, meta, expected, settings):
    cipher = source_worker.codec(settings)
    with factory() as db:
        bounds.bind(db, "", job.org)
        doc = db.execute(
            select(
                sources.c.original,
                sources.c.kind,
                sources.c.separator,
                sources.c.digest,
                sources.c.parser,
                maps.c.payload,
                maps.c.digest.label("map_hash"),
            )
            .join(maps, (maps.c.org == sources.c.org) & (maps.c.doc == sources.c.id))
            .where(
                sources.c.org == job.org,
                sources.c.id == meta["document"],
                maps.c.version == meta["mapping"],
            )
        ).one()
    data = cipher.decrypt(doc.original)
    mapped = json.loads(cipher.decrypt(doc.payload))
    check(
        hashlib.sha256(data).hexdigest()
        == doc.digest
        == meta["sourceHash"]
        == mapped["sha256"]
    )
    check(
        digest(mapped) == doc.map_hash == meta["mappingHash"]
        and mapped["document"] == meta["document"]
        and mapped["version"] == meta["mapping"]
        and mapped["currency"] == "IDR"
        and mapped["unit"] == meta["unit"]
        and mapped["parser"] == doc.parser == source_worker.PARSER
    )
    try:
        parsed = source_worker.parse(
            data, doc.kind, doc.separator, settings.app_env == "production"
        )
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError from exc
    check("error" not in parsed)
    sheet = parsed["sheets"][mapped["sheet"]]
    check(
        sheet["name"] == mapped["sheetName"]
        and len(sheet["rows"]) == len(expected) == mapped["count"]
    )
    columns = mapped["columns"]
    for index, row in enumerate(sheet["rows"]):
        check(
            row["ref"]
            and {k: row["values"][i] for k, i in columns.items()} == expected[index]
        )
    return {
        "sheet": sheet["name"],
        "columns": columns,
        "refs": [row["ref"] for row in sheet["rows"]],
    }


def checkpoint(factory, lease, job, state, stage, cipher):
    payload = seal(cipher, state)
    with factory.begin() as db:
        bounds.bind(db, "", job.org)
        dispatch.heartbeat(db, lease, 60)
        active = db.scalar(
            select(jobs.c.id)
            .where(
                jobs.c.org == job.org,
                jobs.c.id == job.id,
                jobs.c.state == "Queued",
                jobs.c.deadline > now(),
            )
            .with_for_update()
        )
        if not active or not bounds.controls(db, job.org)["new_jobs"]:
            raise InterruptedError()
        values = {
            "processed": len(state["checks"]),
            "stage": stage,
            "updated": now(),
            "payload": payload,
        }
        where = (runs.c.org == job.org) & (runs.c.job == job.id)
        if not db.execute(runs.update().where(where).values(**values)).rowcount:
            db.execute(
                runs.insert().values(org=job.org, job=job.id, version=0, **values)
            )


def inspect(job, contract, settings, factory, lease):
    cipher = source_worker.codec(settings)
    frozen = json.loads(cipher.decrypt(job.frozen))
    check(
        digest(frozen) == job.frozen_hash == contract["inputHash"]
        and contract["company"] == job.org
        and len(frozen["rows"]) == contract["count"]
        and contract["engine"] == ENGINE
        and 1 <= contract["count"] <= 200
        and job.maximum == contract["count"] * contract["rate"]
        and contract["unit"] == frozen["unit"]
    )
    rule = Rule.model_validate(frozen["rule"])
    with factory() as db:
        bounds.bind(db, "", job.org)
        saved = db.scalar(
            select(runs.c.payload).where(runs.c.org == job.org, runs.c.job == job.id)
        )
    if saved:
        state = json.loads(cipher.decrypt(saved))
        check(state["hash"] == job.frozen_hash and state["job"] == job.id)
    else:
        state = {
            **frozen,
            "hash": job.frozen_hash,
            "job": job.id,
            "checks": [],
            "actions": {},
            "history": [],
            "evidence": read_source(factory, job, contract, frozen["rows"], settings),
        }
        checkpoint(factory, lease, job, state, "Source verified", cipher)
    if contract.get("reference") and "comparison" not in state:
        ref = contract["reference"]
        state["comparison"] = read_source(
            factory, job, ref, state["baseline"], settings
        )
        state["referenceUnit"] = ref["unit"]
        checkpoint(factory, lease, job, state, "Reference verified", cipher)
    while len(state["checks"]) < len(state["rows"]):
        start = len(state["checks"])
        for index, row in enumerate(state["rows"][start : start + BATCH], start):
            outcome = verify(rule, row, state["unit"])
            state["checks"].append(dict(id=record_id(job.id, index), **outcome))
        checkpoint(factory, lease, job, state, "Checking records", cipher)
    reconcile(state)
    return state


def verify(rule, row, unit):
    result = evaluate(rule, row, unit)
    values = result["values"]
    issues = result["issues"]
    if "unitCost" in values:
        with localcontext() as ctx:
            ctx.prec = 64
            unit_cost = (Decimal(row["cost"]) / Decimal(row["pack"])).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            check(Decimal(values["unitCost"]) == unit_cost and int(values["pack"]) > 0)
    if any(len(v) > 200 for v in row.values()):
        issues.append("Field exceeds the supported length")
    # Explicit metric dimensions in part names provide a second consistency check.
    m = re.search(
        r"\bM(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)\b",
        row.get("name", ""),
        re.IGNORECASE,
    )
    if m:
        for field, raw in zip(("diameter", "length"), m.groups()):
            if field in values and Decimal(values[field]) != Decimal(raw):
                issues.append("Conflicting " + field + " in name")
    return result


def reconcile(state):
    """Recompute all affected groups from original evidence and approved edits."""
    rule = Rule.model_validate(state["rule"])
    by_identity = defaultdict(list)
    by_sku = defaultdict(list)
    reference = defaultdict(list)
    known = {}
    for n, row in enumerate(state.get("baseline", [])):
        r = verify(rule, row, state["referenceUnit"])
        if row.get("sku"):
            known[norm(row["sku"])] = (n, row, r)
        if not r["issues"]:
            reference[identity(rule, r["values"])].append(n)
    results = []
    for i, (row, initial) in enumerate(
        zip(state["rows"], state["checks"], strict=True)
    ):
        key = initial["id"]
        a = state["actions"].get(key, {})
        raw = {**row, **a.get("changes", {})}
        current = verify(rule, raw, state["unit"]) if a.get("changes") else initial
        values = current["values"]
        result = {
            "id": key,
            "values": values,
            "issues": list(current["issues"]),
            "matches": [],
            "status": "Verified",
        }
        results.append(result)
        if a.get("closed"):
            result["status"] = a["closed"]
            continue
        if key in state.get("challenges", {}):
            result["issues"].append("Confirm " + state["challenges"][key])
        sku = norm(values.get("sku", ""))
        if sku:
            by_sku[sku].append(i)
        if not current["issues"]:
            group = identity(rule, values)
            by_identity[group].append(i)
            result["matches"] = [
                "Reference row " + str(n + 1) for n in reference[group]
            ]
        if sku in known:
            n, baseline, compared = known[sku]
            result["referenceRow"] = n
            for k in FIELDS:
                if (
                    k in values
                    and k in compared["values"]
                    and norm(values[k]) != norm(compared["values"][k])
                ):
                    result["issues"].append("Conflicting " + k + " in reference")
            if compared["issues"] and "stock" not in baseline:
                result["issues"].append("Incomplete reference")
        if state.get("baseline") and "stock" in state["baseline"][0]:
            digital = known[sku][1].get("stock", "").strip() if sku in known else ""
            result["digital"] = digital
            if not digital:
                result["issues"].append("Missing digital stock")
            elif a.get("physical") is None:
                result["issues"].append("Physical count required")
            elif int(digital) != a["physical"]:
                result["issues"].append("Physical count differs from digital stock")
    for group in by_sku.values():
        if len(group) > 1:
            for i in group:
                results[i]["issues"].append("Duplicate SKU")
    for group in by_identity.values():
        for i in group:
            results[i]["matches"] += ["Row " + str(n + 1) for n in group if n != i]
    for r in results:
        if r["status"] != "Verified":
            continue
        if r["matches"]:
            signature = digest(
                [
                    r["values"],
                    r["matches"],
                    [
                        results[int(x[4:]) - 1]["values"]
                        for x in r["matches"]
                        if x.startswith("Row ")
                    ],
                ]
            )
            r["signature"] = signature
            if state["actions"].get(r["id"], {}).get("distinct") != signature:
                r["issues"].append("Possible match")
        if r["issues"]:
            r["status"] = "Review"
    state["results"] = results


def counts(state, version):
    rows = state["results"]
    status = [r["status"] for r in rows]
    possible = sum(
        r["status"] == "Review" and "Possible match" in r["issues"] for r in rows
    )
    pending = status.count("Review")
    return {
        "passed": status.count("Verified"),
        "exceptions": pending - possible,
        "possibleMatches": possible,
        "pending": pending,
        "unresolved": status.count("Unresolved"),
        "excluded": status.count("Excluded"),
        "version": version,
        "manifest": None
        if pending
        else digest([state["job"], state["hash"], version, rows, state["actions"]]),
    }
