"""Frozen schema for 0011_results. Monetary amounts are whole IDR."""

import sqlalchemy as sa


def tables(schema):
    md = sa.MetaData(schema=schema)
    C, S, I, B = sa.Column, sa.String, sa.BigInteger, sa.LargeBinary

    def col(name, t=I, **kw):
        return C(name, t, nullable=False, **kw)

    def key(name, n=36):
        return col(name, S(n), primary_key=True)

    def table(name, *fields):
        return sa.Table(name, md, key("org"), *fields)

    table("reserved_jobs", key("id"))

    def jobref():
        return sa.ForeignKeyConstraint(
            ["org", "job"], ["reserved_jobs.org", "reserved_jobs.id"]
        )

    samples = table("result_samples", key("family", 64), col("selected", sa.Text))
    versions = table(
        "result_versions",
        key("job"),
        col("version", primary_key=True),
        col("digest", S(64)),
        col("payload", B),
        col("created"),
        jobref(),
    )
    sales = table(
        "result_sales",
        key("job"),
        col("version"),
        col("digest", S(64)),
        col("receipt", S(36)),
        col("actor", S(36)),
        col("accepted"),
        col("expires"),
        col("amount"),
        col("released"),
        col("invoice", sa.Text),
        col("pilot", sa.Boolean),
        C("available", I),
        C("reserved", I),
        sa.UniqueConstraint("receipt"),
        sa.ForeignKeyConstraint(
            ["org", "job", "version"],
            ["result_versions.org", "result_versions.job", "result_versions.version"],
        ),
        sa.CheckConstraint(
            "released>=0 AND ((pilot AND amount=0 AND released=0) OR (NOT pilot AND amount>0 AND available>=0 AND reserved>=0))"
        ),
    )

    def saleref():
        return sa.ForeignKeyConstraint(
            ["org", "job"], ["result_sales.org", "result_sales.job"]
        )

    grants = table(
        "result_downloads",
        key("id"),
        col("job", S(36)),
        col("actor", S(36)),
        col("format", S(5)),
        col("expires"),
        C("used", I),
        saleref(),
        sa.CheckConstraint("format IN ('csv','xlsx','json')"),
    )
    disputes = table(
        "result_disputes",
        key("id"),
        col("job", S(36)),
        col("actor", S(36)),
        col("version"),
        col("digest", S(64)),
        col("evidence", B),
        col("created"),
        col("delivered", sa.Boolean),
        col("pilot", sa.Boolean),
        C("decision", S(16)),
        C("reviewer", S(36)),
        C("reason", B),
        C("resolved", I),
        jobref(),
    )
    sa.Index(
        "one_result_dispute",
        disputes.c.org,
        disputes.c.job,
        unique=True,
        postgresql_where=disputes.c.resolved.is_(None),
        sqlite_where=disputes.c.resolved.is_(None),
    )
    sa.Index("result_case_queue", disputes.c.resolved, disputes.c.created)
    remedies = table(
        "result_remedies",
        key("job"),
        col("actor", S(36)),
        col("created"),
        col("action", S(12), primary_key=True),
        col("amount"),
        C("available", I),
        C("reserved", I),
        saleref(),
        sa.CheckConstraint(
            "(action='Refund' AND amount>0 AND available>=0 AND reserved>=0) OR (action='Revoke' AND amount=0)"
        ),
    )
    return samples, versions, sales, grants, disputes, remedies


samples, versions, sales, grants, disputes, remedies = tables("loreact_private")
