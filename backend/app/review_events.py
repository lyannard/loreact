"""Review routing, deadlines and a tenant-scoped mail outbox."""

import smtplib
import ssl
from email.message import EmailMessage
from uuid import uuid4

from sqlalchemy import insert, select, text, update

from . import boundaries as bounds
from .models import Membership, Organization, Profile
from .schema_b06 import notices, tasks
from .workspace import now

ACTIVE = ("Open", "Submitted")


def owner(db, org):
    if bounds.postgres(db):
        return db.scalar(text("select loreact_private.review_owner()"))
    return db.scalar(select(Organization.owner).where(Organization.id == org))


def alert(db, org, key, recipient, event, version):
    db.execute(
        insert(notices).values(
            org=org,
            id=str(uuid4()),
            task=key,
            recipient=recipient,
            event=event,
            version=version,
            created=now(),
            seen=False,
            delivery="pending",
            attempts=0,
            available=now(),
        )
    )


def assign(db, t, user, due, event="Assigned"):
    db.execute(
        update(tasks)
        .where(tasks.c.org == t.org, tasks.c.id == t.id)
        .values(
            assignee=user,
            version=t.version + 1,
            updated=now(),
            due=due,
            escalated=False,
            state="Open",
        )
    )
    alert(db, t.org, t.id, user, event, t.version + 1)


def reassign_member(db, org, user):
    for t in db.execute(
        select(tasks)
        .where(
            tasks.c.org == org.id, tasks.c.assignee == user, tasks.c.state.in_(ACTIVE)
        )
        .with_for_update()
    ):
        assign(db, t, org.owner, t.due, "Member left")


def cancel_tasks(db, org, job):
    db.execute(
        update(tasks)
        .where(tasks.c.org == org, tasks.c.job == job, tasks.c.state.in_(ACTIVE))
        .values(state="Cancelled", version=tasks.c.version + 1, updated=now())
    )


def sync(db, org, job, state, deadline, manager=None):
    previous = {
        t.id: t
        for t in db.execute(
            select(tasks)
            .where(tasks.c.org == org, tasks.c.job == job)
            .with_for_update()
        )
    }
    manager = manager or owner(db, org)
    for n, result in enumerate(state["results"]):
        key = result["id"]
        t = previous.get(key)
        if result["status"] == "Review":
            due = min(deadline, now() + 12 * 3600)
            if not t:
                db.execute(
                    insert(tasks).values(
                        org=org,
                        id=key,
                        ordinal=n,
                        job=job,
                        assignee=manager,
                        due=due,
                        version=1,
                        state="Open",
                        escalated=False,
                        updated=now(),
                    )
                )
                alert(db, org, key, manager, "Review required", 1)
            elif t.state == "Closed":
                assign(db, t, manager, due, "Reopened")
        elif t and t.state in ACTIVE:
            db.execute(
                update(tasks)
                .where(tasks.c.org == org, tasks.c.id == key)
                .values(state="Closed", updated=now(), version=t.version + 1)
            )
            alert(db, org, key, t.assignee, "Review closed", t.version + 1)


def deliver(settings, recipient, key):
    message = EmailMessage()
    message["Subject"] = "A Loreact review was updated"
    message["From"] = settings.smtp_sender
    message["To"] = recipient
    message["Message-ID"] = f"<{key}@{settings.smtp_sender.split('@')[-1]}>"
    message.set_content(
        f"Open Notifications in your Loreact workspace to check your assignments.\n{settings.public_base_url}/workspace.html"
    )
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=8) as server:
        server.starttls(context=ssl.create_default_context())
        server.login(settings.smtp_user, settings.smtp_password)
        server.send_message(message)


def recipient(db, n):
    if bounds.postgres(db):
        return db.scalar(
            text("select loreact_private.review_recipient(:id)"), {"id": n.id}
        )
    return db.scalar(
        select(Profile.email)
        .join(Membership, Membership.user == Profile.id)
        .where(
            Membership.org == n.org,
            Profile.id == n.recipient,
            Profile.notifications.is_(True),
            Profile.deletion_requested_at.is_(None),
            Profile.deletion_started_at.is_(None),
        )
    )


def tick(factory, settings):
    stamp = now()
    overdue = select(tasks).where(
        tasks.c.state.in_(ACTIVE), tasks.c.due <= stamp, ~tasks.c.escalated
    )
    pending = select(notices).where(
        notices.c.delivery.in_(("pending", "sending")), notices.c.available <= stamp
    )
    with factory.begin() as db:
        if bounds.postgres(db):
            org = db.scalar(text("select loreact_private.next_review()"))
        else:
            org = db.scalar(
                overdue.with_only_columns(tasks.c.org).limit(1)
            ) or db.scalar(pending.with_only_columns(notices.c.org).limit(1))
        if not org:
            return False
        bounds.bind(db, "", org)
        task = db.execute(
            overdue.where(tasks.c.org == org).limit(1).with_for_update(skip_locked=True)
        ).first()
        if task:
            db.execute(
                update(tasks)
                .where(tasks.c.org == org, tasks.c.id == task.id)
                .values(escalated=True, version=task.version + 1, updated=stamp)
            )
            for uid in {task.assignee, owner(db, org)}:
                alert(db, org, task.id, uid, "Review overdue", task.version + 1)
            return True
        n = db.execute(
            pending.where(notices.c.org == org)
            .order_by(notices.c.created)
            .limit(1)
            .with_for_update(skip_locked=True)
        ).first()
        if not n:
            return False
        change = update(notices).where(notices.c.org == org, notices.c.id == n.id)
        current = db.execute(
            select(tasks).where(tasks.c.org == org, tasks.c.id == n.task)
        ).one()
        if n.delivery == "sending":
            # SMTP may have accepted this message before the process stopped.
            db.execute(change.values(delivery="unknown"))
            return True
        if (
            not settings.review_mail_enabled
            or n.seen
            or n.version != current.version
            or n.recipient not in (current.assignee, owner(db, org))
        ):
            db.execute(change.values(delivery="skipped"))
            return True
        db.execute(
            change.values(
                delivery="sending", attempts=n.attempts + 1, available=stamp + 120
            )
        )
    with factory.begin() as db:
        bounds.bind(db, "", org)
        email = recipient(db, n)
        if not email:
            db.execute(change.values(delivery="skipped"))
            return True
    try:
        deliver(settings, email, n.id)
        status = "sent"
    except (
        smtplib.SMTPConnectError,
        ConnectionRefusedError,
        smtplib.SMTPAuthenticationError,
    ):
        status = "pending" if n.attempts < 2 else "failed"
    except (OSError, smtplib.SMTPException, UnicodeError, ValueError):
        status = "unknown"
    with factory.begin() as db:
        bounds.bind(db, "", org)
        db.execute(
            change.where(notices.c.delivery == "sending").values(
                delivery=status, available=stamp + 60 * (2**n.attempts)
            )
        )
    return True
