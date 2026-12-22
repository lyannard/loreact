"""Revision 0010. Results stay outside shared workspace snapshots."""

import sqlalchemy as sa


def tables(schema):
    md = sa.MetaData(schema=schema)
    C, S, I = sa.Column, sa.String, sa.BigInteger

    def field(name, t=I, **kw):
        return C(name, t, nullable=False, **kw)

    def key(name):
        return field(name, S(36), primary_key=True)

    def table(name, *cols):
        return sa.Table(name, md, key("org"), *cols)

    table("reserved_jobs", key("id"))
    run = table(
        "job_runs",
        key("job"),
        field("version"),
        field("stage", S(30)),
        field("processed"),
        field("updated"),
        field("payload", sa.LargeBinary),
        C("manifest", S(64)),
        sa.ForeignKeyConstraint(
            ["org", "job"], ["reserved_jobs.org", "reserved_jobs.id"]
        ),
        sa.CheckConstraint("processed BETWEEN 0 AND 200 AND version>=0"),
    )
    task = table(
        "review_tasks",
        key("id"),
        field("job", S(36)),
        field("ordinal"),
        field("assignee", S(36)),
        field("due"),
        field("version"),
        field("state", S(16)),
        field("escalated", sa.Boolean),
        field("updated"),
        sa.ForeignKeyConstraint(["org", "job"], ["job_runs.org", "job_runs.job"]),
        sa.UniqueConstraint("org", "job", "ordinal"),
        sa.CheckConstraint("state IN ('Open','Submitted','Closed','Cancelled')"),
    )
    notice = table(
        "review_notices",
        key("id"),
        field("task", S(36)),
        field("recipient", S(36)),
        field("event", S(40)),
        field("version"),
        field("created"),
        field("seen", sa.Boolean),
        field("delivery", S(16)),
        field("attempts"),
        field("available"),
        sa.ForeignKeyConstraint(
            ["org", "task"], ["review_tasks.org", "review_tasks.id"]
        ),
        sa.UniqueConstraint("org", "task", "recipient", "event", "version"),
    )
    sa.Index("review_due", task.c.state, task.c.escalated, task.c.due)
    sa.Index("review_inbox", notice.c.org, notice.c.recipient, notice.c.created)
    sa.Index("review_mail", notice.c.delivery, notice.c.available)
    return run, task, notice


runs, tasks, notices = tables("loreact_private")
