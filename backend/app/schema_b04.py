"""Encrypted, workspace-scoped interview records, rule versions and pinned evaluations."""

import sqlalchemy as sa


def table(schema):
    md = sa.MetaData(schema=schema)
    C, S = sa.Column, sa.String
    sa.Table("organizations", md, C("id", S(36), primary_key=True))
    t = sa.Table(
        "knowledge",
        md,
        C("org", S(36), sa.ForeignKey("organizations.id"), primary_key=True),
        C("id", S(36), primary_key=True),
        C("kind", S(16), nullable=False),
        C("author", S(36), nullable=False),
        C("state", S(18), nullable=False),
        C("version", sa.Integer, nullable=False),
        C("created", sa.BigInteger, nullable=False),
        C("family", S(36), nullable=False),
        C("payload", sa.LargeBinary, nullable=False),
        sa.CheckConstraint("kind IN ('session','policy','assessment') AND version>0"),
    )
    sa.Index(
        "one_active_policy",
        t.c.org,
        t.c.family,
        unique=True,
        postgresql_where=t.c.state == "Active",
        sqlite_where=t.c.state == "Active",
    )
    return t


records = table("loreact_private")
