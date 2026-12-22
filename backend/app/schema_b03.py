"""Frozen schema for revision 0007_documents."""
import sqlalchemy as sa


def tables(schema):
    md = sa.MetaData(schema=schema)
    C, S, B, I = sa.Column, sa.String, sa.LargeBinary, sa.BigInteger
    sa.Table("organizations", md, C("id", S(36), primary_key=True))
    docs = sa.Table(
        "sources", md,
        C("org", S(36), sa.ForeignKey("organizations.id"), primary_key=True),
        C("id", S(36), primary_key=True),
        C("author", S(36), nullable=False),
        C("operation", S(64), nullable=False),
        C("intent", S(64), nullable=False),
        C("name", B, nullable=False),
        C("kind", S(4), nullable=False),
        C("separator", S(2), nullable=False),
        C("size", I, nullable=False),
        C("received", I, nullable=False),
        C("digest", S(64), nullable=False),
        C("created", I, nullable=False),
        C("expires", I, nullable=False),
        C("state", S(24), nullable=False),
        C("reason", S(256)),
        C("scanner", S(128)),
        C("parser", S(32)),
        C("events", sa.Text, nullable=False),
        C("version", I, nullable=False),
        C("quarantine", B), C("original", B), C("parsed", B),
        sa.UniqueConstraint("org", "author", "operation"),
        sa.CheckConstraint("received BETWEEN 0 AND size AND size BETWEEN 1 AND 10485760"),
        sa.CheckConstraint("state IN ('initiated','receiving','quarantined','scanning','parsing',"
                           "'ready','approved','expired','cancelled','rejected')"),
    )
    sa.Index("ix_sources_expire", docs.c.expires, docs.c.state)
    sa.Index("ix_sources_list", docs.c.org, docs.c.author, docs.c.created)
    maps = sa.Table(
        "source_maps", md,
        C("org", S(36), primary_key=True), C("doc", S(36), primary_key=True),
        C("version", I, primary_key=True), C("reviewer", S(36), nullable=False),
        C("created", I, nullable=False), C("digest", S(64), nullable=False),
        C("operation", S(64), nullable=False), C("payload", B, nullable=False),
        sa.UniqueConstraint("org", "doc", "operation"),
        sa.ForeignKeyConstraint(["org", "doc"], [docs.c.org, docs.c.id]),
    )
    sa.Table("private_objects", md, C("org", S(36), primary_key=True), C("id", S(36), primary_key=True))
    exports = sa.Table(
        "source_exports", md,
        C("org", S(36), primary_key=True), C("id", S(36), primary_key=True),
        C("doc", S(36), nullable=False), C("version", I, nullable=False),
        C("created", I, nullable=False), C("payload", B, nullable=False),
        sa.ForeignKeyConstraint(["org", "id"], ["private_objects.org", "private_objects.id"]),
        sa.ForeignKeyConstraint(["org", "doc", "version"],
                                ["source_maps.org", "source_maps.doc", "source_maps.version"]),
    )
    return docs, maps, exports


sources, maps, exports = tables("loreact_private")
