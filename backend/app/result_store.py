"""Immutable release snapshots. Only server-selected samples cross the unpaid boundary."""

import json

from sqlalchemy import func, select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from . import boundaries as bounds
from .intake import digest
from .processing import counts, seal
from .rule_engine import norm
from .schema_b05 import jobs, quotes
from .schema_b06 import runs
from .schema_b07 import disputes, samples, versions
from .workspace import now, require


def scope(table, org, job):
    return (table.c.org == org) & (table.c.job == job)


def fingerprint(values):
    # Use original cells, independent of file name, headers, row/column order and later corrections.
    return digest(sorted(norm(str(v)) for v in values if str(v).strip()))


def active_case(db, org, job):
    return db.execute(
        select(disputes).where(scope(disputes, org, job), disputes.c.resolved.is_(None))
    ).first()


def freeze(db, job, state, totals, cipher):
    if totals["pending"] or not totals["passed"]:
        return
    org, key = job.org, job.id
    q = db.execute(
        select(quotes).where(quotes.c.org == org, quotes.c.id == job.quote)
    ).one()
    c = json.loads(q.contract)
    version = totals["version"]
    if not (
        digest(c) == q.digest
        and c["company"] == org
        and c["quote"] == job.quote
        and job.maximum == c["count"] * c["rate"] == c["maximum"]
        and c["pilot"] == job.pilot
        and c["inputHash"] == state["hash"] == job.frozen_hash
        and state["job"] == key
        and totals == counts(state, version)
        and totals["passed"] + totals["excluded"] + totals["unresolved"] == c["count"]
    ):
        raise ValueError("Inconsistent result contract")
    proof = state["evidence"]
    keys = state.get("sourceKeys") or [
        fingerprint(row.values()) for row in state["rows"]
    ]
    family = digest(sorted(keys))
    records = []
    eligible = {}
    for i, row in enumerate(state["results"]):
        if row["status"] != "Verified":
            continue
        uid = row["id"]
        evidence = {
            "sheet": proof["sheet"],
            "location": proof["refs"][i],
            "columns": proof["columns"],
            "corrections": state["actions"].get(uid, {}).get("changes", {}),
        }
        if "digital" in row:
            evidence.update(
                digital=row["digital"],
                physical=state["actions"][uid]["physical"],
                stockLocation=state["comparison"]["refs"][row["referenceRow"]],
            )
        records.append(
            {"id": uid, "row": i + 1, "values": row["values"], "evidence": evidence}
        )
        eligible.setdefault(keys[i], uid)
    limit = min(2, len(records) - 1)
    # The first committed set is permanent. Never backfill a sample that became ineligible.
    stmt = (pg_insert if bounds.postgres(db) else sqlite_insert)(samples)
    db.execute(
        stmt.values(
            org=org, family=family, selected=json.dumps(sorted(eligible)[:limit])
        ).on_conflict_do_nothing()
    )
    selected = json.loads(
        db.scalar(
            select(samples.c.selected).where(
                samples.c.org == org, samples.c.family == family
            )
        )
    )
    manifest = {
        "job": key,
        "organization": org,
        "version": version,
        "quote": q.id,
        "quoteDigest": q.digest,
        "counts": totals,
        "total": c["count"],
        "currency": "IDR",
        "rate": c["rate"],
        "maximum": job.maximum,
        "amount": totals["passed"] * c["rate"],
        "pilot": job.pilot,
        "source": c["sourceHash"],
        "rule": c["ruleDigest"],
        "revision": c["revision"],
        "mapping": c["mapping"],
        "mappingHash": c["mappingHash"],
        "terms": c["termsVersion"],
        "retentionDays": c.get("retentionDays", 90),
        "sourceUnit": c["unit"],
        "dimensions": "mm",
        "priceBasis": "IDR per pack",
        "reference": c.get("reference"),
        "sampleIds": [eligible[k] for k in selected[:limit] if k in eligible],
        "recordDigest": digest(records),
    }
    db.execute(
        versions.insert().values(
            org=org,
            job=key,
            version=version,
            digest=digest(manifest),
            created=now(),
            payload=seal(cipher, {"manifest": manifest, "records": records}),
        )
    )


def snapshot(db, job, version, cipher):
    frozen = db.execute(
        select(versions).where(
            scope(versions, job.org, job.id), versions.c.version == version
        )
    ).first()
    require(frozen and frozen.payload, "This version is unavailable.", 409)
    result = json.loads(cipher.decrypt(frozen.payload))
    m = result["manifest"]
    require(
        m["job"] == job.id
        and m["organization"] == job.org
        and m["version"] == version
        and digest(m) == frozen.digest
        and digest(result["records"]) == m["recordDigest"]
        and m["counts"]["passed"] == len(result["records"])
        and m["counts"] == json.loads(job.counts),
        "The manifest changed. Refresh Results.",
        409,
    )
    return m, frozen.digest, result["records"]


def purge(factory):
    """Tombstone encrypted delivery data after the agreed retention window."""
    stamp = now()
    stmt = (
        select(jobs.c.org, jobs.c.id)
        .join(runs, scope(runs, jobs.c.org, jobs.c.id))
        .join(quotes, (quotes.c.org == jobs.c.org) & (quotes.c.id == jobs.c.quote))
        .where(jobs.c.finished.is_not(None), func.length(runs.c.payload) > 0)
    )
    with factory.begin() as db:
        if bounds.postgres(db):
            org = db.scalar(text("select loreact_private.expired_results()"))
            if not org:
                return False
            bounds.bind(db, "", org)
            stmt = stmt.where(
                jobs.c.org == org,
                text(
                    "finished+coalesce((contract::jsonb->>'retentionDays')::integer,90)*86400<=:stamp"
                ),
            ).params(stamp=stamp)
        else:
            stmt = stmt.where(
                jobs.c.finished
                + func.coalesce(
                    func.json_extract(quotes.c.contract, "$.retentionDays"), 90
                )
                * 86400
                <= stamp
            )
        row = db.execute(stmt.limit(1)).first()
        if not row:
            return False
        for table in (runs, versions):
            db.execute(
                update(table).where(scope(table, row.org, row.id)).values(payload=b"")
            )
        db.execute(
            update(disputes)
            .where(scope(disputes, row.org, row.id))
            .values(evidence=b"", reason=None)
        )
        return True
