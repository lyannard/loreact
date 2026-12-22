"""Authenticated expert sessions, human-approved definitions and pinned evaluations."""

import json
import re
from typing import Annotated, Literal
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import Depends, Request
from pydantic import Field, StringConstraints
from sqlalchemy import func, insert, select, update

from . import boundaries as b
from .intake import digest
from .models import Membership
from .rule_engine import ENGINE, Example, Rule, Strict, Text, assess, check_cases
from .schema_b03 import maps, sources
from .schema_b04 import records as r
from .source_worker import codec
from .workspace import advance, audit, get_role, now, require

ROOT = "/api/v1/workspaces/{key}/knowledge"
Answer = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]
Index = Annotated[int, Field(ge=1, le=20)]


class Reference(Strict):
    document: Text
    version: int = Field(ge=1, le=100)


class Start(Strict):
    action: Literal["start"]
    title: Text
    expert: Text
    starts: int = Field(ge=0, le=4102444800)
    zone: Text


class Target(Strict):
    item: Text
    version: int = Field(gt=0)


class Join(Target):
    action: Literal["join"]
    consent: Literal[True]
    processing: bool
    reference: Reference | None = None


class Move(Target):
    action: Literal["pause", "finish", "cancel", "withdraw", "test", "retire"]


class Turn(Target):
    action: Literal["answer"]
    answer: Answer


class Amend(Target):
    action: Literal["correct"]
    turn: Index
    answer: Answer


class Confirm(Target):
    action: Literal["confirm"]
    confirmed: Literal[True]


class Draft(Target):
    action: Literal["draft"]
    rule: Rule
    evidence: dict[Text, Index] = Field(max_length=120)
    examples: list[Example] = Field(min_length=3, max_length=12)
    previous: Text | None = None
    confirmed: Literal[True]


class Approval(Target):
    action: Literal["approve"]
    digest: Text
    confirmed: Literal[True]


class Run(Target):
    action: Literal["evaluate"]
    reference: Reference


Command = Annotated[
    Start | Join | Move | Turn | Amend | Confirm | Draft | Approval | Run,
    Field(discriminator="action"),
]


def question(turns):
    answer = turns[-1]["answer"].casefold()
    if len(turns) == 1:
        if "diameter" in answer and "length" in answer:
            return "If diameter and length agree, what changes when material or pitch differs?"
        if re.search("missing|absent|unknown|hold|reject", answer):
            return "What supplier evidence would clear that hold, and who checks it?"
        if re.search("price|cost|idr|pack", answer):
            return "How do you check the pack quantity and currency before accepting a price?"
        return "Which fields must agree before two items could be the same?"
    if len(turns) == 2:
        return "Which units are acceptable, and what should happen to missing or conflicting values?"
    if len(turns) == 3:
        return (
            "Give one example that passes and a similar one that must go to a person."
        )
    if len(turns) == 4:
        return (
            "Would you apply that decision to every supplier, or are there exceptions?"
        )
    for turn in reversed(turns):
        if re.search(
            r"\b(maybe|sometimes|usually|depends|unsure)\b", turn["answer"], re.I
        ):
            prompt = (
                f"You said “{turn['answer'][:100]}”. What decides when that applies?"
            )
            if all(t["question"] != prompt for t in turns):
                return prompt
    return "What else should a reviewer confirm before using this rule?"


def source(db, org, uid, manager, reference, cipher):
    doc = reference.document
    row = db.execute(
        select(
            sources.c.author,
            sources.c.parsed,
            sources.c.digest,
            maps.c.payload,
            maps.c.digest.label("mapping"),
        )
        .join(maps, (sources.c.org == maps.c.org) & (sources.c.id == maps.c.doc))
        .where(
            sources.c.org == org,
            sources.c.id == doc,
            sources.c.state == "approved",
            maps.c.version == reference.version,
        )
    ).first()
    require(row and (manager or row.author == uid), "Approved source unavailable.", 404)
    m = json.loads(cipher.decrypt(row.payload))
    require(
        digest(m) == row.mapping and m["sha256"] == row.digest and m["document"] == doc,
        "Mapping mismatch.",
        409,
    )
    table = json.loads(cipher.decrypt(row.parsed))["sheets"][m["sheet"]]
    meta = dict(
        **reference.model_dump(),
        sha256=row.digest,
        mapping=row.mapping,
        sheet=m["sheetName"],
        columns=m["columns"],
        unit=m["unit"],
        count=m["count"],
    )
    return meta, table["rows"]


class Store:
    def __init__(self, db, org, actor, settings):
        self.db, self.org, self.uid = db, org.id, actor.id
        self.role = get_role(db, org, actor.id)
        self.manager = self.role in ("Owner", "Admin")
        self.expert = self.manager or self.role == "Expert"
        self.cipher = codec(settings)
        self.settings = settings

    def read(self, row):
        return json.loads(self.cipher.decrypt(row.payload))

    def visible(self, row):
        if row.kind == "session":
            return self.expert and (self.manager or self.uid == row.author)
        if row.kind == "policy":
            return (
                row.state == "Active"
                or self.manager
                or (self.expert and row.author == self.uid)
            )
        return self.manager or row.author == self.uid

    def find(self, key, kind=None, version=None, internal=False):
        row = self.db.execute(
            select(r).where(r.c.org == self.org, r.c.id == key)
        ).first()
        require(
            row and (not kind or row.kind == kind) and (internal or self.visible(row)),
            "Record unavailable.",
            404,
        )
        require(
            version is None or row.version == version,
            "This record changed. Reopen it to continue.",
            409,
        )
        return self.read(row)

    def save(self, data, event, state=None):
        version = data["version"]
        if state:
            data["state"] = state
        data["version"] += 1
        data["events"].append(dict(event=event, actor=self.uid, at=now()))
        sealed = self.cipher.encrypt(json.dumps(data, ensure_ascii=False).encode())
        values = dict(state=data["state"], payload=sealed, version=data["version"])
        limits = b.controls(self.db, self.org)
        count, total = self.db.execute(
            select(func.count(), func.sum(func.length(r.c.payload))).where(
                r.c.org == self.org, r.c.id != data["id"]
            )
        ).one()
        require(
            count < limits["max_items"]
            and (total or 0) + len(sealed) <= limits["max_chars"],
            "Knowledge storage limit reached.",
            409,
        )
        if version:
            changed = self.db.execute(
                update(r)
                .where(
                    r.c.org == self.org, r.c.id == data["id"], r.c.version == version
                )
                .values(**values)
            )
            require(changed.rowcount == 1, "Refresh this record.", 409)
        else:
            self.db.execute(
                insert(r).values(
                    org=self.org,
                    **{
                        k: data[k]
                        for k in ("id", "author", "created", "kind", "family")
                    },
                    **values,
                )
            )
        return data

    def create(self, kind, title, state, family=None, author=None, **fields):
        key = str(uuid4())
        return self.save(
            dict(
                id=key,
                kind=kind,
                title=title,
                author=author or self.uid,
                version=0,
                created=now(),
                family=family or key,
                events=[],
                **fields,
            ),
            "Created",
            state,
        )

    def reference(self, ref):
        require(self.settings.documents_enabled, "Documents are disabled.")
        return source(self.db, self.org, self.uid, self.manager, ref, self.cipher)

    def execute(self, cmd, org, actor):
        action = cmd.action
        require(self.expert or action == "evaluate")
        if action == "start":
            require(self.manager or cmd.expert == self.uid)
            require(get_role(self.db, org, cmd.expert) != "Employee")
            require(
                cmd.starts == 0 or cmd.starts >= now(), "Choose a future time.", 422
            )
            try:
                ZoneInfo(cmd.zone)
            except (ZoneInfoNotFoundError, ValueError):
                require(False, "Check the time zone.", 422)
            return self.create(
                "session",
                cmd.title,
                "Scheduled",
                author=cmd.expert,
                starts=cmd.starts or now(),
                zone=cmd.zone,
                turns=[],
                corrections=[],
                providerEvents=[],
                voiceCount=0,
            )
        d = self.find(cmd.item, version=cmd.version)
        state = d["state"]
        if action == "draft":
            return self.draft(cmd, d)
        if d["kind"] == "session":
            require(self.uid == d["author"] or (self.manager and action == "cancel"))
            require(state not in ("Confirmed", "Cancelled"), "Session is closed.", 409)
            if action == "cancel":
                d.pop("_voice", None)
                return self.save(d, action, "Cancelled")
            if action == "join":
                require(
                    state in ("Scheduled", "Paused", "Live") and d["starts"] <= now(),
                    "This session is not available yet.",
                    409,
                )
                if state == "Scheduled":
                    pref = json.loads(
                        self.db.get(Membership, (self.uid, self.org)).preferences
                        or "{}"
                    )
                    d["context"] = {
                        k: pref[k] for k in ("duties", "tools", "size") if k in pref
                    }
                    d["context"].update(industry=org.industry, role=actor.job_title)
                    d["reference"] = (
                        self.reference(cmd.reference)[0] if cmd.reference else None
                    )
                    subject = pref.get("duties") or actor.job_title or org.industry
                    fields = (
                        ", ".join(d["reference"]["columns"]) if d["reference"] else ""
                    )
                    d["question"] = (
                        f"For “{d['title']}”, which decision do you make when working on {subject[:150]}?"
                    )
                    if fields:
                        d["question"] += f" Consider the mapped fields ({fields})."
                else:
                    require(
                        not cmd.reference,
                        "An existing reference cannot be replaced.",
                        409,
                    )
                d.pop("_voice", None)
                d.update(consentAt=now(), processing=cmd.processing)
                return self.save(
                    d,
                    "Joined with provider consent"
                    if cmd.processing
                    else "Joined without providers",
                    "Live",
                )
            if action in ("correct", "confirm"):
                require(state == "Review", "Complete the interview before review.", 409)
                if action == "correct":
                    require(
                        cmd.turn <= len(d["turns"]) and len(d["corrections"]) < 40,
                        "Check the turn or start a follow-up.",
                        422,
                    )
                    t = d["turns"][cmd.turn - 1]
                    d["corrections"].append(t.copy())
                    t.update(answer=cmd.answer, at=now())
                    d.pop("suggestions", None)
                    d.pop("gaps", None)
                    return self.save(d, action)
                d["confirmedAt"] = now()
                d["transcriptHash"] = digest(d["turns"])
                return self.save(d, action, "Confirmed")
            require(state == "Live", "Rejoin the interview.", 409)
            if action in ("pause", "finish"):
                require(
                    action == "pause" or len(d["turns"]) >= 4,
                    "Answer the first four questions.",
                    422,
                )
                d.pop("_voice", None)
                return self.save(d, action, "Paused" if action == "pause" else "Review")
            require(
                action == "answer" and len(d["turns"]) < 20, "Review your answers.", 409
            )
            d["turns"].append(
                dict(
                    id=len(d["turns"]) + 1,
                    question=d["question"],
                    answer=cmd.answer,
                    at=now(),
                )
            )
            d["question"] = question(d["turns"])
            if len(d["turns"]) == 20:
                d.pop("_voice", None)
                return self.save(d, action, "Review")
            return self.save(d, action)
        require(d["kind"] == "policy", "Select a rule.", 422)
        if action == "evaluate":
            require(state == "Active", "Only active versions can run.", 409)
            return self.evaluate(d, cmd.reference)
        if action == "retire":
            require(self.manager and state == "Active")
            require(
                not self.db.scalar(
                    select(r.c.id).where(
                        r.c.org == self.org,
                        r.c.family == d["family"],
                        r.c.state == "Draft",
                    )
                ),
                "Withdraw the pending revision before retiring this version.",
                409,
            )
            return self.save(d, action, "Retired")
        require(state == "Draft", "This version is closed.", 409)
        if action == "approve":
            require(
                self.manager
                or (
                    self.role == "Expert"
                    and b.allowed(self.db, self.org, self.uid, "approval")
                )
            )
            require(
                cmd.digest == d["digest"]
                and d.get("tested") == d["digest"]
                and d["engine"] == ENGINE,
                "Run and pass tests for this exact version.",
                409,
            )
            session = self.find(d["session"], "session")
            require(
                session["state"] == "Confirmed"
                and session["transcriptHash"] == d["transcriptHash"],
                "The confirmed transcript is unavailable.",
                409,
            )
            if d["previous"]:
                old = self.find(d["previous"], "policy")
                require(old["state"] == "Active", "The active version changed.", 409)
                self.save(old, "Superseded", "Retired")
            d.update(approvedBy=self.uid, approvedAt=now())
            return self.save(d, action, "Active")
        require(self.manager or d["author"] == self.uid)
        if action == "withdraw":
            return self.save(d, action, "Withdrawn")
        require(action == "test", "Invalid rule action.", 422)
        d["tests"] = check_cases(
            Rule.model_validate(d["rule"]),
            [Example.model_validate(x) for x in d["examples"]],
        )
        d["tested"] = (
            d["digest"]
            if all(x["actual"] == x["expected"] for x in d["tests"])
            else None
        )
        return self.save(d, action)

    def draft(self, cmd, session):
        require(
            session["kind"] == "session" and session["state"] == "Confirmed",
            "Confirm a transcript first.",
            409,
        )
        require(self.uid == session["author"] or self.manager)
        fields = set(cmd.rule.requiredFields) | {
            "alias:" + key for key in cmd.rule.materialAliases
        }
        require(
            set(cmd.evidence) == fields
            and max(cmd.evidence.values()) <= len(session["turns"]),
            "Link each requirement and alias to an answer.",
            422,
        )
        require(
            cmd.examples[0].expected == "Pass"
            and not cmd.examples[0].compare
            and any(case.expected == "Review" for case in cmd.examples)
            and len({digest([e.values, e.unit, e.compare]) for e in cmd.examples})
            == len(cmd.examples),
            "Start with a passing example, include a review case and use distinct inputs.",
            422,
        )
        previous = cmd.previous
        family = None
        revision = 1
        if previous:
            parent = self.find(previous, "policy")
            require(
                parent["state"] in ("Active", "Draft"),
                "Choose the active version or open draft.",
                409,
            )
            require(self.manager or self.uid == parent["author"])
            family = parent["family"]
            count = self.db.scalar(
                select(func.count())
                .select_from(r)
                .where(r.c.org == self.org, r.c.family == family)
            )
            if parent["state"] == "Draft":
                require(self.manager or parent["author"] == self.uid)
                self.save(parent, "Revised", "Withdrawn")
                previous = parent["previous"]
            require(
                not self.db.scalar(
                    select(r.c.id).where(
                        r.c.org == self.org, r.c.family == family, r.c.state == "Draft"
                    )
                ),
                "Resolve the open draft first.",
                409,
            )
            revision = count + 1
        payload = dict(
            rule=cmd.rule.model_dump(),
            engine=ENGINE,
            examples=[x.model_dump() for x in cmd.examples],
            evidence=cmd.evidence,
            session=session["id"],
            transcriptHash=session["transcriptHash"],
            reference=session["reference"],
            previous=previous,
            revision=revision,
        )
        return self.create(
            "policy",
            cmd.rule.name,
            "Draft",
            family=family,
            digest=digest(payload),
            **payload,
        )

    def evaluate(self, policy, ref, replay=None):
        require(policy["engine"] == ENGINE, "Pinned interpreter unavailable.", 409)
        meta, rows = self.reference(ref)
        values = [
            {k: row["values"][i] for k, i in meta["columns"].items()} for row in rows
        ]
        results = assess(Rule.model_validate(policy["rule"]), values, meta["unit"])
        payload = dict(
            policy=policy["id"],
            digest=policy["digest"],
            engine=ENGINE,
            reference=meta,
            results=results,
        )
        if replay:
            require(replay["resultHash"] == digest(payload), "Replay mismatch.", 409)
            return payload
        return self.create(
            "assessment",
            policy["title"] + " · v" + str(policy["revision"]),
            "Evaluated",
            diagnosticOnly=True,
            resultHash=digest(payload),
            **payload,
        )


def mount(app, current, mutation, identity, rate):
    from . import interview_provider

    factory = app.state.db_factory
    settings = app.state.settings

    def scope(db, auth, key, write=False):
        actor = identity(db, auth)
        org = b.workspace_scope(db, actor.id, key, write)
        return Store(db, org, actor, settings), org, actor

    @app.get(ROOT)
    def listing(key: str, auth=Depends(current)):
        with factory() as db:
            store, _, _ = scope(db, auth, key)
            records = []
            for row in db.execute(
                select(r).where(r.c.org == key).order_by(r.c.created.desc(), r.c.id)
            ):
                if store.visible(row):
                    d = store.read(row)
                    records.append(
                        {
                            k: d[k]
                            for k in (
                                "id",
                                "title",
                                "version",
                                "kind",
                                "state",
                                "author",
                                "revision",
                                "starts",
                                "created",
                            )
                            if k in d
                        }
                    )
            enabled = (
                settings.model_calls_enabled and b.controls(db, key)["model_calls"]
            )
            return dict(
                items=records,
                synthesis=bool(enabled and settings.synthesis_url),
                dialogue=bool(enabled and settings.dialogue_url),
                voice=bool(enabled and settings.speech_url),
            )

    @app.get(ROOT + "/{item}")
    def detail(key: str, item: str, auth=Depends(current)):
        with factory() as db:
            store, _, _ = scope(db, auth, key)
            d = store.find(item)
            d.pop("_voice", None)
            if d["kind"] == "assessment":
                policy = store.find(d["policy"], "policy", internal=True)
                store.evaluate(
                    policy,
                    Reference.model_validate(
                        {k: d["reference"][k] for k in ("document", "version")}
                    ),
                    d,
                )
                d["replayed"] = True
                if d.get("diagnosticOnly"):
                    d["results"] = [
                        {"status": r["status"], "issues": r["issues"], "values": {}}
                        for r in d["results"]
                    ]
            if d["kind"] == "policy" and not (
                store.manager or (store.expert and d["author"] == store.uid)
            ):
                return {
                    k: d[k]
                    for k in (
                        "id",
                        "kind",
                        "state",
                        "title",
                        "revision",
                        "version",
                        "rule",
                        "digest",
                        "engine",
                    )
                }
            return d

    @app.post(ROOT)
    def command(key: str, body: Command, request: Request, auth=Depends(mutation)):
        rate(request, "knowledge", auth[1].id, 120)
        b.fingerprint(request.headers.get("Idempotency-Key", ""))
        with factory.begin() as db:
            store, org, actor = scope(db, auth, key, True)
            claim = b.Claim(db, request, actor.id, "knowledge/" + key, body, key)
            if claim.previous:
                store.find(claim.previous["resource"])
                return dict(
                    id=claim.previous["resource"], version=claim.previous["version"]
                )
            result = store.execute(body, org, actor)
            if body.action in (
                "approve",
                "retire",
                "draft",
                "withdraw",
                "confirm",
                "start",
                "cancel",
                "evaluate",
            ):
                advance(db, org, org.version)
                audit(db, org, actor.id, "Knowledge " + body.action, result["id"])
            claim.finish(key, result["version"], result["id"])
            return dict(id=result["id"], version=result["version"])

    interview_provider.mount(app, mutation, scope, rate)
