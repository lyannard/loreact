"""Structured support. Staff grants are session-bound and distinct from tenant roles."""

from typing import Literal
from uuid import UUID, uuid4

from fastapi import Depends, Query, Request
from pydantic import Field, SecretStr
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from .errors import ApiError
from sqlalchemy import text
from . import boundaries as bounds
from .models import Membership, Organization, Profile, Session, SupportCase, SupportEvent, WorkItem
from .workspace import BASE, Strict, advance, audit, get_role, now, require

OPS = "/api/v1/operations"
Category = Literal[
    "Account access", "Invitations", "Document import", "Rule review", "Task assignment", "Data privacy"
]
Outcome = Literal["Issue corrected", "No fault found", "Duplicate request", "Guidance provided"]


class Unlock(Strict):
    password: SecretStr = Field(min_length=1, max_length=128)


class Submit(Strict):
    category: Category
    version: int = Field(gt=0, strict=True)


class Transition(Strict):
    action: Literal["claim", "release", "escalate", "resolve", "reopen"]
    outcome: Outcome | None = None
    version: int = Field(gt=0, strict=True)


def event(db, actor, action, ticket=None):
    db.add(SupportEvent(id=str(uuid4()), actor=actor, action=action, ticket=ticket, created=now()))


def eligible(app, actor):
    return (
        app.state.settings.staff_actions_enabled and UUID(actor.id) in app.state.settings.staff_user_ids
    )


def view(ticket, staff_id=None):
    data = dict(
        id=ticket.id,
        category=ticket.category,
        state=ticket.state,
        version=ticket.version,
        outcome=ticket.outcome,
        created=ticket.created,
        updated=ticket.updated,
    )
    if staff_id:
        data.update(org=ticket.org, mine=ticket.handler == staff_id)
    return data


def count(db, model, *clauses):
    return db.scalar(select(func.count()).select_from(model).where(*clauses))


def save_case(db):
    try:
        db.flush()
    except IntegrityError as exc:
        raise ApiError(409, "duplicate_case", "An active request already covers this issue.") from exc


def mount(app, current, mutation, identity, rate_limit, reauthenticate, provider):
    factory = app.state.db_factory

    def staff(db, auth, unlocked=True):
        actor = identity(db, auth)
        require(eligible(app, actor), "Staff authorization required.")
        session = db.get(Session, auth[0].digest, with_for_update=True, populate_existing=True)
        require(session and session.expires_at > now(), "Please sign in again.", 401)
        if unlocked and (session.staff_until or 0) <= now():
            raise ApiError(403, "staff_locked", "Unlock the staff console again.")
        bounds.bind(db, actor.id, mode="staff")
        return actor, session

    from . import result_cases
    result_cases.mount(app,current,mutation,staff,rate_limit)

    @app.get(BASE + "/{key}/support")
    def requests(key: str, page: int = Query(1, ge=1, le=100000), auth=Depends(current)):
        with factory() as db:
            actor = identity(db, auth)
            org = bounds.workspace_scope(db, actor.id, key)
            require(get_role(db, org, actor.id) in ("Owner", "Admin"))
            query = (
                select(SupportCase)
                .where(SupportCase.org == key)
                .order_by(SupportCase.updated.desc(), SupportCase.id)
                .offset((page - 1) * 20)
                .limit(21)
            )
            rows = db.scalars(query).all()
            return {"cases": [view(t) for t in rows[:20]], "more": len(rows) > 20}

    @app.post(BASE + "/{key}/support")
    def submit(key: str, body: Submit, request: Request, auth=Depends(mutation)):
        rate_limit(request, "support", auth[1].id, 10)
        with factory.begin() as db:
            actor = identity(db, auth)
            org = bounds.workspace_scope(db, actor.id, key, write=True)
            require(get_role(db, org, actor.id) in ("Owner", "Admin"))
            claim = bounds.Claim(db, request, actor.id, "support/" + key, body, key)
            if claim.previous:
                previous = db.scalar(
                    select(SupportCase).where(
                        SupportCase.org == key, SupportCase.id == claim.previous["resource"]
                    )
                )
                require(previous, "Request unavailable.", 404)
                return claim.result(view(previous))
            advance(db, org, body.version)
            ticket = SupportCase(
                id=str(uuid4()),
                org=key,
                category=body.category,
                state="Open",
                version=1,
                created=now(),
                updated=now(),
                open_key=key + ":" + body.category,
            )
            db.add(ticket)
            save_case(db)
            event(db, actor.id, "Request submitted", ticket.id)
            audit(db, org, actor.id, "Support request submitted", ticket.id)
            claim.finish(key, org.version, ticket.id)
            return claim.result(view(ticket))

    @app.post(OPS + "/unlock")
    def unlock(body: Unlock, request: Request, auth=Depends(mutation)):
        rate_limit(request, "unlock", auth[1].id, 4)
        with factory() as db:
            actor, _ = staff(db, auth, False)
            token = reauthenticate(actor, body.password.get_secret_value(), auth[0].digest)
            provider.logout(token)
        with factory.begin() as db:
            actor, session = staff(db, auth, False)
            session.staff_until = min(now() + 600, session.expires_at)
            event(db, actor.id, "Console unlocked")
            return {"until": session.staff_until}

    @app.post(OPS + "/lock")
    def lock(auth=Depends(mutation)):
        with factory.begin() as db:
            actor, session = staff(db, auth, False)
            session.staff_until = None
            event(db, actor.id, "Console locked")
            return {"ok": True}

    @app.get(OPS)
    def console(
        request: Request,
        page: int = Query(1, ge=1, le=100000),
        state: Literal[
            "Active", "All", "Mine", "Open", "In review", "Escalated", "Resolved"
        ] = "Active",
        reference: str = Query("", max_length=36, pattern=r"^[a-fA-F0-9-]*$"),
        auth=Depends(current),
    ):
        rate_limit(request, "operations", auth[1].id, 100)
        with factory.begin() as db:
            actor, session = staff(db, auth)
            query = select(SupportCase)
            if state == "Active":
                query = query.where(SupportCase.state != "Resolved")
            elif state == "Mine":
                query = query.where(SupportCase.handler == actor.id, SupportCase.state != "Resolved")
            elif state != "All":
                query = query.where(SupportCase.state == state)
            if reference:
                query = query.where(
                    SupportCase.id.startswith(reference.lower())
                    | SupportCase.org.startswith(reference.lower())
                )
            rows = db.scalars(
                query.order_by(SupportCase.updated.desc(), SupportCase.id)
                .offset((page - 1) * 20)
                .limit(21)
            ).all()
            pending = SupportCase.state != "Resolved"
            totals = (
                db.execute(text("SELECT * FROM loreact_private.staff_totals()")).one()
                if bounds.postgres(db)
                else None
            )
            stats = dict(
                organizations=totals.organizations if totals else count(db, Organization),
                accounts=count(db, Profile),
                deletions=count(db, Profile, Profile.deletion_requested_at.is_not(None)),
                active=count(db, SupportCase, pending),
                overdue=count(db, SupportCase, pending, SupportCase.created <= now() - 86400),
                escalated=count(db, SupportCase, SupportCase.state == "Escalated"),
                sessions=count(db, Session, Session.expires_at > now()),
                jobs=totals.jobs if totals else count(db, WorkItem, WorkItem.kind == "job"),
            )
            history = db.scalars(
                select(SupportEvent)
                .where(SupportEvent.action != "Console viewed")
                .order_by(SupportEvent.created.desc(), SupportEvent.id)
                .limit(30)
            ).all()
            own_orgs = set(db.scalars(select(Membership.org).where(Membership.user == actor.id)))
            event(db, actor.id, "Console viewed")
            return dict(
                until=session.staff_until,
                serverTime=now(),
                stats=stats,
                more=len(rows) > 20,
                cases=[dict(view(t, actor.id), restricted=t.org in own_orgs) for t in rows[:20]],
                history=[
                    dict(
                        action=e.action,
                        created=e.created,
                        ticket=e.ticket,
                        who="You"
                        if e.actor == actor.id
                        else ("Workspace" if e.action == "Request submitted" else "Staff"),
                    )
                    for e in history
                ],
            )

    @app.post(OPS + "/cases/{ticket_id}")
    def transition(ticket_id: str, body: Transition, request: Request, auth=Depends(mutation)):
        rate_limit(request, "case_change", auth[1].id, 40)
        with factory.begin() as db:
            actor, _ = staff(db, auth)
            t = db.get(SupportCase, ticket_id, with_for_update=True)
            require(t, "Request unavailable.", 404)
            require(
                not db.get(Membership, (actor.id, t.org)),
                "A different operator must review your organization's request.",
            )
            require(t.version == body.version, "Request changed. Refresh the queue.", 409)
            action = body.action
            require(
                (body.outcome is not None) == (action == "resolve"),
                "Choose an outcome only when resolving a request.",
                422,
            )
            state, handler = t.state, t.handler
            if action == "claim":
                stale = state == "In review" and t.updated <= now() - 86400 and handler != actor.id
                require(stale or state in ("Open", "Escalated"), "Request is no longer available.", 409)
                state, handler = "In review", actor.id
            elif action == "reopen":
                require(state == "Resolved", "Only resolved requests can reopen.", 409)
                state, handler = "Open", None
            else:
                require(state == "In review" and handler == actor.id, "Claim this request first.")
                state = {"release": "Open", "escalate": "Escalated", "resolve": "Resolved"}[action]
                handler = None
            try:
                result = db.execute(
                    update(SupportCase)
                    .where(SupportCase.id == t.id, SupportCase.version == body.version)
                    .values(
                        state=state,
                        handler=handler,
                        outcome=body.outcome,
                        updated=now(),
                        version=t.version + 1,
                        open_key=None if state == "Resolved" else t.org + ":" + t.category,
                    )
                    .execution_options(synchronize_session=False)
                )
            except IntegrityError as exc:
                raise ApiError(
                    409, "duplicate_case", "A newer request already covers this issue."
                ) from exc
            require(result.rowcount == 1, "Request changed. Refresh the queue.", 409)
            event(
                db,
                actor.id,
                {
                    "claim": "Reassigned after 24h" if t.state == "In review" else "Claimed",
                    "release": "Returned to queue",
                    "escalate": "Escalated",
                    "resolve": "Resolved · " + (body.outcome or ""),
                    "reopen": "Reopened",
                }[action],
                t.id,
            )
            db.refresh(t)
            return view(t, actor.id)
