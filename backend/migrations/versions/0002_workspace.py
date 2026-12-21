"""Organization access, work and audit history."""

import sqlalchemy as sa
from alembic import op

revision = "0002_workspace"
down_revision = "0001_identity"
branch_labels = depends_on = None


def upgrade():
    schema = "loreact_private" if op.get_context().dialect.name == "postgresql" else None
    prefix = f"{schema}." if schema else ""
    profile = prefix + "loreact_profiles.id"

    def col(name, kind, key=False, *args):
        return sa.Column(name, kind, *args, primary_key=key, nullable=False)

    def scoped(table, *fields):
        op.create_table(
            table,
            col(
                "org",
                sa.String(36),
                True,
                sa.ForeignKey(prefix + "organizations.id", ondelete="CASCADE"),
            ),
            *fields,
            schema=schema,
        )

    op.create_table(
        "organizations",
        col("id", sa.String(36), True),
        col("name", sa.String(80)),
        col("industry", sa.String(80)),
        sa.Column("code", sa.String(6), unique=True, nullable=False),
        col("owner", sa.String(36), False, sa.ForeignKey(profile)),
        col("version", sa.Integer()),
        col("locked", sa.Boolean()),
        schema=schema,
    )
    scoped(
        "memberships",
        col("user", sa.String(36), True, sa.ForeignKey(profile, ondelete="CASCADE")),
        col("role", sa.String(12)),
        sa.CheckConstraint("role IN ('Admin','Expert','Employee')", name="ck_member_role"),
    )
    scoped(
        "invitations",
        col("email", sa.String(320), True),
        col("role", sa.String(12)),
        col("expires", sa.BigInteger()),
    )
    scoped(
        "work_items",
        col("id", sa.String(36), True),
        col("kind", sa.String(20)),
        col("author", sa.String(36)),
        col("created", sa.BigInteger()),
        col("data", sa.Text()),
    )
    scoped(
        "org_audit",
        col("version", sa.Integer(), True),
        col("actor", sa.String(36)),
        col("event", sa.String(80)),
        col("target", sa.String(320)),
        col("created", sa.BigInteger()),
    )
    if schema:
        op.execute("REVOKE ALL ON ALL TABLES IN SCHEMA loreact_private FROM PUBLIC")
        for role in ("anon", "authenticated"):
            op.execute(f"""DO $$ BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role}') THEN
                    REVOKE ALL ON ALL TABLES IN SCHEMA loreact_private FROM {role};
                END IF;
            END $$""")


def downgrade():
    schema = "loreact_private" if op.get_context().dialect.name == "postgresql" else None
    for table in ("org_audit", "work_items", "invitations", "memberships", "organizations"):
        op.drop_table(table, schema=schema)
