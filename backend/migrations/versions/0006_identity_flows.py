"""Short-lived sign-in transactions, separate from authenticated sessions."""
from alembic import op
import sqlalchemy as sa

revision = "0006_identity_flows"
down_revision = "0005_boundaries"


def upgrade():
    schema = "loreact_private" if op.get_context().dialect.name == "postgresql" else None
    op.create_table(
        "auth_flows",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("expires", sa.BigInteger(), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        schema=schema,
    )
    op.create_index("ix_auth_flow_expiry", "auth_flows", ["expires"], schema=schema)


def downgrade():
    raise RuntimeError("Restore from a verified backup instead of destructive downgrade")
