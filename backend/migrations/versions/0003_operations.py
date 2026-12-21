"""Internal access windows, support workflow and independent audit."""

import sqlalchemy as sa
from alembic import op

revision = "0003_operations"
down_revision = "0002_workspace"
branch_labels = depends_on = None


def schema_name():
    return "loreact_private" if op.get_context().dialect.name == "postgresql" else None


def upgrade():
    schema = schema_name()
    prefix = "loreact_private." if schema else ""
    op.add_column("loreact_sessions", sa.Column("staff_until", sa.BigInteger()), schema=schema)
    op.create_table(
        "support_cases",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org", sa.String(36), sa.ForeignKey(prefix + "organizations.id"), nullable=False),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("handler", sa.String(36)),
        sa.Column("outcome", sa.String(50)),
        sa.Column("created", sa.BigInteger(), nullable=False),
        sa.Column("updated", sa.BigInteger(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("open_key", sa.String(80), unique=True),
        sa.CheckConstraint(
            "state IN ('Open','In review','Escalated','Resolved')", name="ck_support_state"
        ),
        schema=schema,
    )
    op.create_table(
        "support_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("ticket", sa.String(36), sa.ForeignKey(prefix + "support_cases.id")),
        sa.Column("actor", sa.String(36), nullable=False),
        sa.Column("action", sa.String(80), nullable=False),
        sa.Column("created", sa.BigInteger(), nullable=False),
        schema=schema,
    )
    op.create_index("ix_support_org", "support_cases", ["org"], schema=schema)
    op.create_index("ix_support_time", "support_events", ["created"], schema=schema)
    if schema:
        tables = "loreact_private.support_cases, loreact_private.support_events"
        op.execute(f"REVOKE ALL ON {tables} FROM PUBLIC")
        for role in ("anon", "authenticated"):
            op.execute(f"""DO $$ BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role}') THEN
                    REVOKE ALL ON {tables} FROM {role};
                END IF;
            END $$""")


def downgrade():
    schema = schema_name()
    op.drop_table("support_events", schema=schema)
    op.drop_table("support_cases", schema=schema)
    op.drop_column("loreact_sessions", "staff_until", schema=schema)
