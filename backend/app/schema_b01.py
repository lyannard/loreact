"""Frozen table definitions for migration 0005. Extend through later revisions."""

import sqlalchemy as sa


def tables(schema):
    md = sa.MetaData(schema=schema)
    C = sa.Column
    S = sa.String
    I = sa.Integer
    T = sa.BigInteger

    def field(name, type_, **kw):
        return C(name, type_, nullable=False, **kw)

    parent = sa.Table("organizations", md, field("id", S(36), primary_key=True))
    members = sa.Table(
        "memberships", md, field("org", S(36), primary_key=True), field("user", S(36), primary_key=True)
    )

    def scoped(name, *columns):
        return sa.Table(
            name, md, C("org", S(36), sa.ForeignKey(parent.c.id), primary_key=True), *columns
        )

    grants = scoped(
        "member_grants",
        field("subject", S(36), primary_key=True),
        field("capability", S(24), primary_key=True),
        field("issued_by", S(36)),
        field("issued_at", T),
        sa.ForeignKeyConstraint(
            ["org", "subject"], [members.c.org, members.c.user], ondelete="CASCADE"
        ),
        sa.CheckConstraint("capability IN ('approval','budget','finance','export')"),
    )
    limits = scoped(
        "tenant_controls",
        field("max_items", I, server_default="500"),
        field("max_chars", I, server_default="2000000"),
        field("max_objects", T, server_default="104857600"),
        *(
            field(flag, sa.Boolean, server_default=sa.false())
            for flag in ("new_jobs", "model_calls", "payments", "external_writes")
        ),
        sa.CheckConstraint(
            "max_items BETWEEN 1 AND 500 AND max_chars BETWEEN 1 AND 2000000 AND max_objects>=0"
        ),
    )
    # Workspace creation and invitation acceptance have no tenant until a successful commit.
    claims = sa.Table(
        "request_claims",
        md,
        field("actor", S(36), primary_key=True),
        field("route", S(128), primary_key=True),
        field("key_hash", S(64), primary_key=True),
        field("body_hash", S(64)),
        field("operation", S(36), unique=True),
        C("org", S(36), sa.ForeignKey(parent.c.id)),
        C("version", I),
        C("resource", S(36)),
        field("created", T),
    )
    sa.Index("ix_claim_org_actor", claims.c.org, claims.c.actor, claims.c.created)
    objects = scoped(
        "private_objects",
        field("id", S(36), primary_key=True),
        field("bytes", T),
        field("sha256", S(64)),
        field("created", T),
        sa.CheckConstraint("bytes>=0 AND length(sha256)=64"),
    )
    queue = scoped(
        "dispatch",
        field("id", S(36), primary_key=True),
        field("kind", S(12)),
        field("topic", S(64)),
        field("ref", S(128)),
        field("dedupe", S(128)),
        field("state", S(12)),
        field("available", T),
        field("attempts", I),
        field("fence", I),
        C("holder", S(36)),
        C("lease_until", T),
        field("created", T),
        sa.UniqueConstraint("org", "kind", "dedupe"),
        sa.CheckConstraint("kind IN ('outbox','job') AND state IN ('ready','leased','done','dead')"),
        sa.CheckConstraint("attempts>=0 AND fence>=0"),
        sa.CheckConstraint(
            "(state='leased' AND holder IS NOT NULL AND lease_until IS NOT NULL) OR (state<>'leased' AND holder IS NULL AND lease_until IS NULL)"
        ),
    )
    sa.Index(
        "ix_dispatch_claim", queue.c.org, queue.c.kind, queue.c.state, queue.c.available, queue.c.id
    )
    receipts = scoped(
        "consumer_receipts",
        field("event_id", S(36), primary_key=True),
        field("consumer", S(64), primary_key=True),
        field("created", T),
        sa.ForeignKeyConstraint(["org", "event_id"], [queue.c.org, queue.c.id]),
    )
    heads = scoped("workspace_heads", field("version", I), field("delivered", T))
    return grants, limits, claims, objects, queue, receipts, heads


grants, limits, claims, objects, queue, receipts, heads = tables("loreact_private")
