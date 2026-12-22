"""Tenant access and collaboration. Every command commits with its audit entry."""

from datetime import date
import json
import re
import secrets
import time
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import Depends, Request
from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    StringConstraints,
    field_validator,
)
from sqlalchemy import delete, func, select, update, text, insert
from . import boundaries as bounds, dispatch, invitations
from .schema_b01 import grants, limits

from .errors import ApiError
from .models import Audit, Invitation, Membership, Organization, Profile, Session, WorkItem

BASE = "/api/v1/workspaces"
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=800)]
Role = Literal["Admin", "Expert", "Employee"]
Column = Literal["sku", "name", "material", "diameter", "length", "pitch", "pack", "cost", "category"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    @field_validator("*", mode="after")
    @classmethod
    def clean_text(cls, value):
        if isinstance(value, str) and any(ord(c) < 32 and c not in "\n\r" for c in value):
            raise ValueError("Control characters are invalid here.")
        return value


class Create(Strict):
    name: Name
    industry: Name


class Join(Strict):
    code: str = Field(pattern=r"^[0-9]{6}$")


class Command(Strict):
    version: int = Field(gt=0, strict=True)


class SendInvitation(Command):
    email: EmailStr


class Invite(Command):
    action: Literal["invite"]
    renew: bool = False
    email: EmailStr
    role: Role


class Cancel(Command):
    action: Literal["revoke"]
    email: EmailStr


class RoleChange(Command):
    action: Literal["role"]
    user: Name
    role: Role


class Remove(Command):
    action: Literal["remove"]
    user: Name


class Transfer(Command):
    action: Literal["transfer"]
    user: Name
    password: SecretStr = Field(min_length=1, max_length=128)


class GrantChange(Command):
    action: Literal["permission"]
    user: Name
    capability: Literal["approval", "finance", "budget", "export"]
    enabled: bool = Field(strict=True)
    password: SecretStr = Field(min_length=1, max_length=128)


class Lookup(Strict):
    key: str = Field(min_length=16, max_length=128)


class SettingsChange(Command):
    action: Literal["settings"]
    name: Name
    industry: Name


class Toggle(Command):
    action: Literal["rotate", "pause", "resume", "leave"]


class CompanyPreferences(Command):
    action: Literal["companyPreferences"]
    retention: Literal[30, 90, 180, 365]
    recipient: Name
    billingEmail: EmailStr
    address: Note


class Retention(Command):
    action: Literal["retention"]
    retention: Literal[30, 90, 180, 365]


class ReadUpdates(Command):
    action: Literal["seen"]
    through: int = Field(ge=0)


class RuleAction(Command):
    action: Literal["runChecks", "withdraw"]
    item: Name


class SetupStep(Command):
    action: Literal["setupStep"]
    field: Literal["size", "duties", "tools", "tour"]
    value: Note


class Personal(Command):
    action: Literal["personal"]
    duties: Note
    tools: Name
    notices: bool
    meetings: bool
    seen: int = Field(ge=0, le=9999999999)


class Decision(Command):
    action: Literal["dispute", "respond", "returnJob", "closeCase"]
    item: Name
    reason: Note


class FollowUp(Command):
    action: Literal["cancelJob", "archive", "erase", "resumeMeeting", "cancelMeeting"]
    item: Name


class Meeting(Command):
    action: Literal["meeting"]
    title: Name
    assignee: Name
    starts: int = Field(ge=0, le=4102444800)


class Finish(Command):
    action: Literal["finishMeeting"]
    item: Name
    answers: list[Note] = Field(min_length=3, max_length=3)


class Scenario(Command):
    action: Literal["scenario"]
    item: Name
    fields: list[Column] = Field(max_length=9)
    expected: Literal["Pass", "Review"]


class Interview(Command):
    action: Literal["interview"]
    title: Name
    answers: list[Note] = Field(min_length=3, max_length=3)


class Rule(Command):
    action: Literal["rule"]
    title: Name
    interview: Name
    previous: Name | None = None
    required: list[Column] = Field(min_length=1, max_length=7)


class EditRule(Command):
    action: Literal["editRule"]
    item: Name
    title: Name
    required: list[Column] = Field(min_length=1, max_length=7)


class Review(Command):
    action: Literal["approve", "retire", "complete", "reopen", "accept"]
    item: Name


class Task(Command):
    action: Literal["task"]
    title: Name
    assignee: Name
    details: Note
    due: date | None = None
    priority: Literal["Normal", "High", "Low"] = "Normal"
    edit: Name | None = None


class Import(Command):
    action: Literal["import"]
    title: str = Field(min_length=1, max_length=180)
    rule: Name
    replaces: Name | None = None
    sourceRows: list[Annotated[str, Field(max_length=200)]] = Field(min_length=1, max_length=250)
    columns: dict[Column, Annotated[str, Field(min_length=1, max_length=200)]]
    rows: list[dict[Column, Annotated[str, Field(max_length=200)]]] = Field(
        min_length=1, max_length=250
    )


Change = Annotated[
    CompanyPreferences
    | Retention
    | ReadUpdates
    | RuleAction
    | Personal
    | SetupStep
    | Decision
    | FollowUp
    | Meeting
    | Finish
    | Scenario
    | Invite
    | Cancel
    | RoleChange
    | Remove
    | GrantChange
    | Transfer
    | SettingsChange
    | Toggle
    | Interview
    | Rule
    | EditRule
    | Review
    | Task
    | Import,
    Field(discriminator="action"),
]


def now():
    return int(time.time())


def require(condition, message="You do not have access to this action.", status=403):
    if not condition:
        raise ApiError(status, "workspace", message)


def new_code(db):
    if bounds.postgres(db):
        db.execute(text("SELECT pg_advisory_xact_lock(1316349)"))
    for _ in range(16):
        code = f"{secrets.randbelow(1000000):06d}"
        used = (
            db.scalar(text("SELECT loreact_private.code_used(:code)"), {"code": code})
            if bounds.postgres(db)
            else db.scalar(select(Organization.id).where(Organization.code == code))
        )
        if not used:
            return code
    raise ApiError(503, "busy", "Try again later.")


def audit(db, org, user, event, target=""):
    dispatch.enqueue(
        db, org.id, "outbox", "workspace.changed", str(org.version), f"audit:{org.version}"
    )
    db.add(
        Audit(org=org.id, version=org.version, actor=user, event=event, target=target, created=now())
    )


def advance(db, org, version):
    changed = db.execute(
        update(Organization)
        .where(Organization.id == org.id, Organization.version == version)
        .values(version=version + 1)
        .execution_options(synchronize_session=False)
    )
    require(changed.rowcount == 1, "Your workspace changed. Refresh before trying again.", 409)
    db.refresh(org)


def get_role(db, org, uid):
    membership = db.get(Membership, (uid, org.id)) if org else None
    require(membership, "Workspace unavailable.", 404)
    return "Owner" if uid == org.owner else membership.role


def members(db, org):
    return db.execute(
        select(Membership, Profile)
        .join(Profile, Profile.id == Membership.user)
        .where(Membership.org == org.id)
        .order_by(Profile.name, Profile.id)
    ).all()


def entries(db, org):
    return db.scalars(
        select(WorkItem).where(WorkItem.org == org.id).order_by(WorkItem.created.desc(), WorkItem.id)
    ).all()


def visible(item, data, role, uid):
    if role in ("Owner", "Admin"):
        return True
    if item.kind == "meeting":
        return data["assignee"] == uid and role == "Expert"
    if item.kind == "task":
        return data["assignee"] == uid
    if item.kind == "rule":
        return data["state"] == "Active" or role == "Expert"
    if item.kind == "interview":
        return role == "Expert"
    return item.author == uid


def evaluate(required, fields, expected, automatic=False):
    missing = sorted(set(required) - set(fields))
    return dict(
        fields=fields,
        expected=expected,
        actual="Review" if missing else "Pass",
        missing=missing,
        automatic=automatic,
    )


def work(db, org, actor, role, cmd):
    manager = role in ("Owner", "Admin")
    action = cmd.action
    uid = actor.id

    def find(key, kind):
        obj = db.get(WorkItem, (key, org.id))
        require(obj and obj.kind == kind, "Record unavailable.", 404)
        return obj, json.loads(obj.data)

    if isinstance(cmd, RuleAction):
        require(manager or role == "Expert")
        obj, data = find(cmd.item, "rule")
        require(data["state"] == "Draft", "Choose a draft rule.", 409)
        require(manager or obj.author == uid)
        if action == "withdraw":
            data["state"] = "Withdrawn"
            event = "Draft withdrawn"
        else:
            required = ["sku", "name", *data["required"]]
            samples = [(required, "Pass")] + [
                ([f for f in required if f != missing], "Review") for missing in required
            ]
            custom = [t for t in data.get("tests", []) if not t.get("automatic")]
            data["tests"] = [
                evaluate(required, fields, expected, True) for fields, expected in samples
            ] + custom
            event = "Required fields tested"
        data["updated"] = now()
        obj.data = json.dumps(data)
        return event, obj.id
    if isinstance(cmd, Scenario):
        require(manager or role == "Expert")
        obj, data = find(cmd.item, "rule")
        require(data["state"] == "Draft", "Test a draft revision instead.", 409)
        require(manager or obj.author == uid)
        tests = data.get("tests", [])
        require(len(tests) < 60, "Edit the draft to reset tests.", 409)
        data["tests"] = [*tests, evaluate(["sku", "name", *data["required"]], cmd.fields, cmd.expected)]
        data["updated"] = now()
        obj.data = json.dumps(data)
        return "Scenario evaluated", obj.id
    if isinstance(cmd, (Decision, FollowUp, Finish)):
        meeting = action in ("finishMeeting", "cancelMeeting", "resumeMeeting")
        obj, data = find(cmd.item, "meeting" if meeting else "job")
        require(
            manager
            or (data.get("assignee") == uid and role == "Expert" if meeting else obj.author == uid)
        )
        state = data["state"]
        history = data.get("history", [])
        require(
            len(history) < 80
            or action in ("erase", "archive", "respond", "closeCase", "finishMeeting", "cancelMeeting"),
            "Review history limit reached.",
            409,
        )
        if action == "finishMeeting":
            require(
                state in ("Scheduled", "Started")
                and data["assignee"] == uid
                and (manager or role == "Expert"),
                "Only the assigned expert can submit.",
                403,
            )
            obj.kind = "interview"
            obj.author = uid
            data.update(answers=cmd.answers, state="Completed", completed=now())
        elif action in ("cancelMeeting", "resumeMeeting"):
            require(state in ("Scheduled", "Started"), "Meeting no longer available.", 409)
            if action == "resumeMeeting":
                require(data["assignee"] == uid)
            data["state"] = "Cancelled" if action == "cancelMeeting" else "Started"
        elif action == "cancelJob":
            require(
                state in ("Ready", "Changes requested"), "Only unaccepted jobs can be cancelled.", 409
            )
            data["state"] = "Cancelled"
        elif action == "returnJob":
            require(manager)
            require(state == "Ready", "Only submitted jobs can be returned.", 409)
            data["state"] = "Changes requested"
        elif action == "dispute":
            require(
                state == "Accepted" and not data.get("erased") and not data.get("hold"),
                "A delivered job is required.",
                409,
            )
            data.update(hold=True, openedBy=uid)
        elif action == "respond":
            require(manager and data.get("hold") and not data.get("reply"))
            data["reply"] = cmd.reason
        elif action == "closeCase":
            require(
                data.get("hold")
                and data.get("reply")
                and (
                    uid == data["openedBy"]
                    or (role == "Owner" and not db.get(Membership, (data["openedBy"], org.id)))
                )
            )
            data.update(hold=False, reply=None)
        elif action == "archive":
            require(
                manager
                and state in ("Accepted", "Cancelled", "Superseded")
                and not data.get("hold")
                and not data.get("archived")
            )
            data.update(archived=now())
        elif action == "erase":
            require(
                role == "Owner"
                and data.get("archived")
                and not data.get("hold")
                and not data.get("erased")
            )
            days = json.loads(org.preferences or "{}").get("retention", 90)
            require(now() >= data["archived"] + days * 86400, "Retention window is still active.", 409)
            data = dict(
                state=state,
                archived=data["archived"],
                erased=True,
                total=len(data["rows"]),
                rows=[],
                title="Removed document",
                ruleTitle=data["ruleTitle"],
            )
            history = []
        data["history"] = [*history, dict(action=action, at=now(), reason=getattr(cmd, "reason", ""))]
        obj.data = json.dumps(data, ensure_ascii=False)
        return {
            "dispute": "Dispute opened",
            "respond": "Resolution proposed",
            "closeCase": "Dispute closed",
            "returnJob": "Correction requested",
            "cancelJob": "Job cancelled",
            "archive": "Job archived",
            "erase": "Job data removed",
            "resumeMeeting": "Interview started",
            "finishMeeting": "Interview completed",
            "cancelMeeting": "Interview cancelled",
        }[action], obj.id
    if isinstance(cmd, (Rule, EditRule)):
        require(manager or role == "Expert")
        require(
            len(set(cmd.required)) == len(cmd.required)
            and not {"sku", "name"}.intersection(cmd.required),
            "Choose unique additional fields.",
            422,
        )
    if isinstance(cmd, EditRule):
        obj, data = find(cmd.item, "rule")
        require(manager or obj.author == uid)
        require(data["state"] == "Draft", "Only draft rules can change.", 409)
        data.update(title=cmd.title, required=cmd.required, tests=[], updated=now())
        obj.data = json.dumps(data)
        return "Rule draft updated", obj.id
    if isinstance(cmd, Review):
        kind = {"approve": "rule", "retire": "rule", "accept": "job"}.get(action, "task")
        obj, data = find(cmd.item, kind)
        require(
            manager
            or (kind == "task" and data["assignee"] == uid)
            or (
                role == "Expert" and action == "approve" and bounds.allowed(db, org.id, uid, "approval")
            )
        )
        before, after = {
            "approve": ("Draft", "Active"),
            "retire": ("Active", "Retired"),
            "accept": ("Ready", "Accepted"),
            "complete": ("Open", "Done"),
            "reopen": ("Done", "Open"),
        }[action]
        require(data["state"] == before, "This item has already changed.", 409)
        if action == "approve":
            require(
                any(t.get("automatic") for t in data.get("tests", [])),
                "Run the required-field checks before approval.",
                409,
            )
            require(
                all(t["expected"] == t["actual"] for t in data.get("tests", [])),
                "Resolve failed tests before approval.",
                409,
            )
            if data.get("previous"):
                prior, old = find(data["previous"], "rule")
                require(old["state"] == "Active", "This revision is obsolete.", 409)
                old["state"] = "Retired"
                prior.data = json.dumps(old)
        if action == "retire":
            require(
                not any(
                    o.kind == "rule"
                    and (r := json.loads(o.data)).get("previous") == obj.id
                    and r["state"] == "Draft"
                    for o in entries(db, org)
                ),
                "Withdraw the pending revision before retiring its source.",
                409,
            )
        if action == "accept":
            data["acceptedAt"] = now()
        data["updated"] = now()
        data["state"] = after
        obj.data = json.dumps(data)
        return f"{kind.title()} marked {after.lower()}", obj.id

    quota = bounds.controls(db, org.id)
    require(
        db.scalar(select(func.count()).select_from(WorkItem).where(WorkItem.org == org.id))
        < quota["max_items"],
        "Workspace item limit reached.",
        409,
    )
    data = cmd.model_dump(mode="json", exclude={"action", "version"})
    kind = action
    if isinstance(cmd, Meeting):
        require(manager or role == "Expert" and cmd.assignee == uid)
        require(get_role(db, org, cmd.assignee) in ("Owner", "Admin", "Expert"))
        require(cmd.starts > now(), "Choose a future start time.", 422)
        data["state"] = "Scheduled"
    elif isinstance(cmd, Interview):
        require(manager or role == "Expert")
    elif isinstance(cmd, Rule):
        find(cmd.interview, "interview")
        data["revision"] = 1
        if cmd.previous:
            _, prior = find(cmd.previous, "rule")
            require(
                prior["state"] == "Active" and prior["interview"] == cmd.interview,
                "Choose an active source rule.",
                409,
            )
            require(
                not any(
                    o.kind == "rule"
                    and (r := json.loads(o.data)).get("previous") == cmd.previous
                    and r["state"] == "Draft"
                    for o in entries(db, org)
                ),
                "A revision is already awaiting review.",
                409,
            )
            data["revision"] = prior.get("revision", 1) + 1
        data["state"] = "Draft"
    elif isinstance(cmd, Task):
        require(manager)
        get_role(db, org, cmd.assignee)
        data["state"] = "Open"
        if cmd.edit:
            obj, existing = find(cmd.edit, "task")
            require(existing["state"] == "Open", "Only open tasks can be edited.", 409)
            data["updated"] = now()
            obj.data = json.dumps(data)
            return "Task updated", obj.id
    elif isinstance(cmd, Import):
        kind = "job"
        if cmd.replaces:
            prior, old = find(cmd.replaces, "job")
            require(manager or prior.author == uid)
            require(old["state"] == "Changes requested", "This correction is closed.", 409)
            old["state"] = "Superseded"
            prior.data = json.dumps(old, ensure_ascii=False)
        _, rule = find(cmd.rule, "rule")
        require(
            all(v.strip() for v in [cmd.title, *cmd.sourceRows, *cmd.columns.values()]),
            "Provide a file name, headers and row references.",
            422,
        )
        require(rule["state"] == "Active", "Choose an active rule.", 409)
        require(
            len(cmd.rows) == len(cmd.sourceRows)
            and len(set(cmd.columns.values())) == len(cmd.columns)
            and all(set(row) == set(cmd.columns) for row in cmd.rows),
            "Check the source rows and column mapping.",
            422,
        )
        seen = set()
        for i, row in enumerate(cmd.rows, 1):
            for field in ["sku", "name", *rule["required"]]:
                require(row.get(field, "").strip(), f"Record {i} needs {field}.", 422)
            sku = row["sku"].strip().lower()
            require(sku not in seen, f"Duplicate SKU in record {i}.", 422)
            seen.add(sku)
            for field in ("diameter", "length", "pitch", "cost", "pack"):
                value = row.get(field)
                if value:
                    if field in ("diameter", "length", "pitch"):
                        require(
                            any(c in "123456789" for c in value),
                            f"Record {i} needs a positive {field}.",
                            422,
                        )
                    pattern = (
                        r"[1-9][0-9]{0,11}" if field == "pack" else r"[0-9]{1,15}(?:\.[0-9]{1,10})?"
                    )
                    require(re.fullmatch(pattern, value), f"Check {field} in record {i}.", 422)
        data.update(state="Ready", ruleTitle=rule["title"], required=rule["required"])
    else:
        raise ApiError(422, "action", "Unknown command.")
    encoded = json.dumps(data, ensure_ascii=False)
    total = db.scalar(select(func.sum(func.length(WorkItem.data))).where(WorkItem.org == org.id)) or 0
    require(total + len(encoded) <= quota["max_chars"], "Workspace storage limit reached.", 409)
    item = WorkItem(id=str(uuid4()), org=org.id, author=uid, created=now(), kind=kind, data=encoded)
    db.add(item)
    return f"{kind.title()} created", item.id


def change(db, org, actor, role, cmd):
    owner = role == "Owner"
    manager = owner or role == "Admin"
    action = cmd.action
    if isinstance(cmd, GrantChange):
        require(owner and actor.id != cmd.user)
        target = get_role(db, org, cmd.user)
        if cmd.capability == "approval" and cmd.enabled:
            require(target == "Expert", "Delegate rule approval to an expert.", 422)
        bounds.set_grant(db, org.id, cmd.user, cmd.capability, cmd.enabled, actor.id)
        return cmd.capability.title() + (" granted" if cmd.enabled else " revoked"), cmd.user
    if isinstance(cmd, Retention):
        require(owner)
        preferences = json.loads(org.preferences or "{}")
        preferences["retention"] = cmd.retention
        org.preferences = json.dumps(preferences)
        return "Retention updated", ""
    if isinstance(cmd, ReadUpdates):
        member = db.get(Membership, (actor.id, org.id))
        pref = json.loads(member.preferences or "{}")
        pref["seen"] = max(pref.get("seen", 0), min(cmd.through, now()))
        member.preferences = json.dumps(pref)
        return "Notifications read", actor.id
    if isinstance(cmd, CompanyPreferences):
        require(owner)
        org.preferences = json.dumps(cmd.model_dump(exclude={"version", "action"}))
        return "Company preferences saved", ""
    if isinstance(cmd, SetupStep):
        member = db.get(Membership, (actor.id, org.id))
        pref = json.loads(member.preferences or "{}")
        if cmd.field == "size":
            require(cmd.value in ("1–10", "11–50", "51–200", "201–500", "501+", "Unknown"),
                    "Choose a company size.", 422)
        if cmd.field == "tools":
            require(len(cmd.value) <= 80, "Enter up to 80 characters.", 422)
        if cmd.field == "tour":
            require(cmd.value in ("start", "skip") and all(pref.get(k) for k in ("size", "duties", "tools")),
                    "Finish your work profile first.", 422)
            pref.pop("onboarding", None)
        pref[cmd.field] = cmd.value
        member.preferences = json.dumps(pref)
        return "Work profile updated", actor.id
    if isinstance(cmd, Personal):
        member = db.get(Membership, (actor.id, org.id))
        preferences = json.loads(member.preferences or "{}")
        preferences.update(cmd.model_dump(exclude={"version", "action"}))
        member.preferences = json.dumps(preferences)
        return "Work preferences saved", actor.id
    if isinstance(cmd, SettingsChange):
        require(owner)
        org.name, org.industry = cmd.name, cmd.industry
        return "Organization updated", org.name
    if action in ("pause", "resume", "rotate"):
        require(owner)
        if action == "rotate":
            org.code = new_code(db)
            db.execute(delete(Invitation).where(Invitation.org == org.id))
            return "Code rotated and invitations cleared", ""
        org.locked = action == "pause"
        return ("Joining paused" if org.locked else "Joining resumed"), ""
    if isinstance(cmd, (Invite, Cancel)):
        require(manager)
        email = str(cmd.email).lower()
        old = db.get(Invitation, (email, org.id))
        require(owner or not old or old.role != "Admin")
        if isinstance(cmd, Cancel):
            require(old, "Invitation unavailable.", 404)
            db.delete(old)
            return "Invitation revoked", email
        require(owner or cmd.role != "Admin")
        require(not org.locked, "Joining is paused.", 409)
        require(
            not any(p.email.lower() == email for _, p in members(db, org)),
            "This person is already a member.",
            409,
        )
        if cmd.renew:
            require(old and old.role == cmd.role, "Refresh your invitation list.", 409)
            old.expires = now() + 604800
            return "Invitation renewed", email
        require(not old or old.expires <= now(), "An invitation is already open.", 409)
        db.execute(delete(Invitation).where(Invitation.org == org.id, Invitation.expires <= now()))
        require(
            db.scalar(select(func.count()).select_from(Invitation).where(Invitation.org == org.id))
            < 100,
            "Revoke an invitation before adding another.",
            409,
        )
        db.add(Invitation(org=org.id, email=email, role=cmd.role, expires=now() + 604800))
        return "Invited as " + cmd.role, email
    if isinstance(cmd, (RoleChange, Remove, Transfer)) or action == "leave":
        user = actor.id if action == "leave" else cmd.user
        target = get_role(db, org, user)
        require(target != "Owner", "Transfer ownership first.", 409)
        member = db.get(Membership, (user, org.id))
        if isinstance(cmd, Transfer):
            require(owner and target == "Admin")
            profile = db.get(Profile, user, with_for_update=True)
            require(profile.deletion_requested_at is None, "This account cannot take ownership.", 409)
            db.execute(delete(grants).where(grants.c.org == org.id, grants.c.subject == user))
            org.owner = user
            return "Ownership transferred", user
        if action != "leave":
            require(owner or (manager and target != "Admin"))
        if isinstance(cmd, RoleChange):
            require(owner or cmd.role != "Admin")
            if cmd.role == "Employee":
                require(
                    not any(
                        t.kind == "meeting"
                        and json.loads(t.data)["assignee"] == user
                        and json.loads(t.data)["state"] != "Cancelled"
                        for t in entries(db, org)
                    ),
                    "Cancel outstanding interviews first.",
                    409,
                )
            if member.role != cmd.role:
                db.execute(delete(grants).where(grants.c.org == org.id, grants.c.subject == user))
            member.role = cmd.role
            return "Role changed to " + cmd.role, user
        for item in entries(db, org):
            if item.kind == "meeting":
                data = json.loads(item.data)
                if data["assignee"] == user and data["state"] in ("Scheduled", "Started"):
                    data["assignee"] = org.owner
                    item.data = json.dumps(data)
            if item.kind == "task":
                data = json.loads(item.data)
                if data["assignee"] == user and data["state"] == "Open":
                    data["assignee"] = org.owner
                    item.data = json.dumps(data)
        from .review_events import reassign_member
        reassign_member(db,org,user)
        db.delete(member)
        return ("Member left" if action == "leave" else "Member removed"), user
    return work(db, org, actor, role, cmd)


def mount(app, current, current_mutation, rate_limit, reauthenticate, provider):
    from . import operations

    factory = app.state.db_factory

    def identity(db, auth):
        session, actor, _ = auth
        active = db.get(Session, session.digest)
        require(active and active.expires_at > now(), "Please sign in again.", 401)
        profile = db.get(Profile, actor.id)
        require(
            profile and profile.deletion_requested_at is None and profile.deletion_started_at is None,
            "Account access is suspended.",
        )
        policy = app.state.settings.policy_version
        require(not policy or profile.policy_version == policy, "Review your account policies.", 403)
        bounds.bind(db, actor.id)
        return profile

    from . import intake, knowledge, budget
    from . import results
    results.mount(app,current,current_mutation,identity,rate_limit)
    from . import reviews
    reviews.mount(app,current,current_mutation,identity,rate_limit)
    budget.mount(app,current,current_mutation,identity,rate_limit)
    knowledge.mount(app,current,current_mutation,identity,rate_limit)
    intake.mount(app, current, current_mutation, identity, rate_limit)
    operations.mount(app, current, current_mutation, identity, rate_limit, reauthenticate, provider)

    @app.post("/api/v1/account/revoke-others")
    def revoke(auth=Depends(current_mutation)):
        with factory.begin() as db:
            session, actor, _ = auth
            count = db.execute(
                delete(Session).where(Session.user_id == actor.id, Session.digest != session.digest)
            ).rowcount
            return {"revoked": count}

    @app.get(BASE)
    def index(auth=Depends(current)):
        with factory() as db:
            actor = identity(db, auth)
            sessions = db.scalars(
                select(Session).where(Session.user_id == actor.id, Session.expires_at > now())
            ).all()
            orgs = db.scalars(
                select(Organization)
                .join(Membership)
                .where(Membership.user == actor.id)
                .order_by(Organization.name)
            ).all()
            return {
                "documents": app.state.settings.documents_enabled,
                "serverTime": now(),
                "staff": operations.eligible(app, actor),
                "sessions": [
                    {"current": s.digest == auth[0].digest, "expires": s.expires_at} for s in sessions
                ],
                "organizations": [{"id": o.id, "name": o.name} for o in orgs],
            }

    @app.post(BASE)
    def create(body: Create, request: Request, auth=Depends(current_mutation)):
        rate_limit(request, "create", auth[1].id, 5)
        with factory.begin() as db:
            actor = identity(db, auth)
            claim = bounds.Claim(db, request, actor.id, "create", body)
            if claim.previous:
                old = bounds.workspace_scope(db, actor.id, claim.previous["org"])
                require(old.owner == actor.id)
                return claim.result({"id": old.id})
            db.refresh(actor, with_for_update=True)
            require(actor.deletion_requested_at is None)
            require(
                db.scalar(
                    select(func.count()).select_from(Organization).where(Organization.owner == actor.id)
                )
                < 10,
                "Organization limit reached.",
                409,
            )
            org = Organization(id=str(uuid4()), owner=actor.id, code=new_code(db), **body.model_dump())
            bounds.bind(db, actor.id, org.id)
            db.add(org)
            db.flush()
            db.execute(insert(limits).values(org=org.id, new_jobs=app.state.settings.app_env=="development" and app.state.settings.new_jobs_enabled))
            db.add(Membership(org=org.id, user=actor.id, preferences='{"onboarding":true}', role="Admin"))
            audit(db, org, actor.id, "Organization created")
            claim.finish(org.id, org.version)
            return claim.result({"id": org.id})

    @app.post(BASE + "/join")
    def join(body: Join, request: Request, auth=Depends(current_mutation)):
        rate_limit(request, "join", auth[1].id, 6)
        with factory.begin() as db:
            actor = identity(db, auth)
            claim = bounds.Claim(db, request, actor.id, "join", body)
            if claim.previous:
                old = bounds.workspace_scope(db, actor.id, claim.previous["org"])
                return claim.result({"id": old.id})
            if bounds.postgres(db):
                dest = db.scalar(
                    text("SELECT loreact_private.invite_target(:code)"), {"code": body.code}
                )
                require(dest, "Check the code and invited email, or request another invitation.", 403)
                bounds.bind(db, actor.id, dest)
            org = db.scalar(
                select(Organization).where(Organization.code == body.code).with_for_update()
            )
            invite = db.get(Invitation, (actor.email.lower(), org.id)) if org else None
            require(
                invite
                and not org.locked
                and invite.expires > now()
                and not db.get(Membership, (actor.id, org.id)),
                "Check the code and invited email, or request another invitation.",
                403,
            )
            advance(db, org, org.version)
            db.add(Membership(org=org.id, user=actor.id, preferences='{"onboarding":true}', role=invite.role))
            db.delete(invite)
            audit(db, org, actor.id, "Member joined as " + invite.role)
            claim.finish(org.id, org.version)
            return claim.result({"id": org.id})

    @app.post(BASE + "/{key}/invitations/send")
    def deliver(key: str, body: SendInvitation, request: Request, auth=Depends(current_mutation)):
        settings = app.state.settings
        require(settings.invitation_mail_enabled, "Email delivery is disabled.", 403)
        address = str(body.email).lower()
        rate_limit(request, "mail-sender", auth[1].id, 10)
        with factory() as db:
            actor = identity(db, auth)
            org = bounds.workspace_scope(db, actor.id, key)
            role = get_role(db, org, actor.id)
            require(role in ("Owner", "Admin"))
            invitation = db.get(Invitation, (address, key))
            require(org.version == body.version and not org.locked and invitation
                    and invitation.expires > now(), "Refresh the invitation list.", 409)
            require(role == "Owner" or invitation.role != "Admin")
            details = (org.name, org.code, invitation.expires)
        rate_limit(request, "mail-recipient", address, 3)
        invitations.send(settings, address, *details)
        return {"accepted": True}

    @app.get(BASE + "/{key}")
    def detail(key: str, auth=Depends(current)):
        with factory() as db:
            actor = identity(db, auth)
            org = bounds.workspace_scope(db, actor.id, key)
            role = get_role(db, org, actor.id)
            manager = role in ("Owner", "Admin")
            result = dict(
                id=org.id,
                name=org.name,
                industry=org.industry,
                version=org.version,
                role=role,
                personal=json.loads(db.get(Membership, (actor.id, org.id)).preferences or "{}"),
                members=[],
                items=[],
            )
            result["onboarding"] = result["personal"].pop("onboarding", False)
            capabilities = {}
            for subject, ability in db.execute(
                select(grants.c.subject, grants.c.capability)
                .where(grants.c.org == key)
                .order_by(grants.c.capability)
            ):
                capabilities.setdefault(subject, []).append(ability)
            result["permissions"] = capabilities.get(actor.id, [])
            for member, profile in members(db, org):
                row = dict(
                    id=profile.id,
                    name=profile.name or "Team member",
                    role="Owner" if org.owner == profile.id else member.role,
                )
                if role == "Owner":
                    row["permissions"] = capabilities.get(profile.id, [])
                if manager:
                    row["email"] = profile.email
                result["members"].append(row)
            for item in entries(db, org):
                data = json.loads(item.data)
                if visible(item, data, role, actor.id):
                    result["items"].append(
                        dict(
                            kind=item.kind, id=item.id, author=item.author, created=item.created, **data
                        )
                    )
            if manager:
                result.update(
                    companyPreferences=json.loads(org.preferences or "{}"),
                    code=org.code,
                    locked=org.locked,
                    invitationMail=app.state.settings.invitation_mail_enabled,
                    invitations=[
                        dict(email=i.email, role=i.role, expires=i.expires)
                        for i in db.scalars(select(Invitation).where(Invitation.org == key))
                    ],
                )
                result["audit"] = [
                    dict(actor=a.actor, event=a.event, target=a.target, created=a.created)
                    for a in db.scalars(
                        select(Audit).where(Audit.org == key).order_by(Audit.version.desc()).limit(100)
                    )
                ]
            return result

    @app.get(BASE + "/{key}/requests/{operation}")
    def request_status(key: str, operation: str, auth=Depends(current)):
        with factory() as db:
            actor = identity(db, auth)
            bounds.workspace_scope(db, actor.id, key)
            return bounds.receipt(db, actor.id, key, operation=operation)

    @app.post(BASE + "/{key}/requests/lookup")
    def lookup(key: str, body: Lookup, request: Request, auth=Depends(current_mutation)):
        rate_limit(request, "lookup", auth[1].id, 60)
        with factory() as db:
            actor = identity(db, auth)
            bounds.workspace_scope(db, actor.id, key)
            return bounds.receipt(db, actor.id, key, key=body.key)

    @app.post(BASE + "/{key}")
    def command(key: str, body: Change, request: Request, auth=Depends(current_mutation)):
        rate_limit(request, "workspace", auth[1].id, 100)
        if isinstance(body, Invite):
            rate_limit(request, "invite", auth[1].id, 12)
        if isinstance(body, (Transfer, GrantChange)):
            rate_limit(request, "transfer", auth[1].id, 3)
            with factory() as db:
                actor = identity(db, auth)
                require(get_role(db, bounds.workspace_scope(db, actor.id, key), actor.id) == "Owner")
                token = reauthenticate(actor, body.password.get_secret_value(), auth[0].digest)
                provider.logout(token)
        with factory.begin() as db:
            actor = identity(db, auth)
            org = bounds.workspace_scope(db, actor.id, key, write=True)
            role = get_role(db, org, actor.id)
            claim = bounds.Claim(db, request, actor.id, "command/" + key, body, key)
            if claim.previous:
                require(
                    role == claim.previous["resource"],
                    "Your permissions changed. Refresh the workspace.",
                    403,
                )
                return claim.result({"ok": True, "version": claim.previous["version"]})
            advance(db, org, body.version)
            event, target = change(db, org, actor, role, body)
            audit(db, org, actor.id, event, target)
            claim.finish(key, org.version, role)
            return claim.result({"ok": True, "version": org.version})
