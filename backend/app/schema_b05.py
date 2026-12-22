"""Frozen B05 contract, credit and hold schema."""

import sqlalchemy as sa


def tables(schema):
    md = sa.MetaData(schema=schema)
    C, S, I = sa.Column, sa.String, sa.BigInteger
    sa.Table("organizations", md, C("id", S(36), primary_key=True))

    def table(name, *fields):
        return sa.Table(
            name,
            md,
            C("org", S(36), sa.ForeignKey("organizations.id"), primary_key=True),
            *fields,
        )

    def col(name, kind=I):
        return C(name, kind, nullable=False)

    wallet = table(
        "credit_accounts",
        col("available"),
        col("reserved"),
        sa.CheckConstraint(
            "available>=0 AND reserved>=0 AND available+reserved<=9000000000000000"
        ),
    )
    offers = table(
        "job_quotes",
        C("id", S(36), primary_key=True),
        col("requester", S(36)),
        col("document", S(36)),
        col("policy", S(36)),
        col("created"),
        col("expires"),
        col("digest", S(64)),
        col("contract", sa.Text),
        col("state", S(16)),
        sa.CheckConstraint(
            "state IN ('Open','Submitted','Withdrawn','Expired','Superseded')"
        ),
    )
    sa.Index("quote_history", offers.c.org, offers.c.created, offers.c.id)
    sa.Index("pending_expiry", offers.c.state, offers.c.expires)
    jobs = table(
        "reserved_jobs",
        C("id", S(36), primary_key=True),
        col("quote", S(36)),
        col("approver", S(36)),
        col("created"),
        col("deadline"),
        col("maximum"),
        col("state", S(20)),
        col("frozen_hash", S(64)),
        C("frozen", sa.LargeBinary),
        C("counts", sa.Text),
        C("finished", I),
        C("closed_by", S(36)),
        C("reason", S(140)),
        col("pilot", sa.Boolean),
        sa.UniqueConstraint("org", "quote"),
        sa.ForeignKeyConstraint(["org", "quote"], ["job_quotes.org", "job_quotes.id"]),
        sa.CheckConstraint(
            "state IN ('Queued','Review','Cancelled','Failed','Expired','No eligible','Acknowledged')"
        ),
        sa.CheckConstraint("(pilot AND maximum=0) OR (NOT pilot AND maximum>0)"),
    )
    sa.Index("reservation_expiry", jobs.c.state, jobs.c.deadline)
    postings = table(
        "credit_entries",
        C("job", S(36), primary_key=True),
        C("kind", S(12), primary_key=True),
        col("amount"),
        col("created"),
        col("available"),
        col("reserved"),
        sa.ForeignKeyConstraint(
            ["org", "job"], ["reserved_jobs.org", "reserved_jobs.id"]
        ),
        sa.CheckConstraint(
            "kind IN ('reserve','release') AND amount>0 AND available>=0 AND reserved>=0"
        ),
    )
    return wallet, offers, jobs, postings


accounts, quotes, jobs, entries = tables("loreact_private")
