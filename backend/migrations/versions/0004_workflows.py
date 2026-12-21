"""Account protection, company settings and per-member preferences."""

import sqlalchemy as sa
from alembic import op

revision = "0004_workflows"
down_revision = "0003_operations"
branch_labels = depends_on = None

fields = {
    "loreact_profiles": {
        "factor": sa.Text,
        "pending_factor": sa.Text,
        "used_step": sa.BigInteger,
        "recovery": sa.Text,
    },
    "organizations": {"preferences": sa.Text},
    "memberships": {"preferences": sa.Text},
}


def schema():
    return "loreact_private" if op.get_context().dialect.name == "postgresql" else None


def upgrade():
    for table, columns in fields.items():
        for name, kind in columns.items():
            op.add_column(table, sa.Column(name, kind(), nullable=True), schema=schema())


def downgrade():
    for table, columns in fields.items():
        for name in columns:
            op.drop_column(table, name, schema=schema())
