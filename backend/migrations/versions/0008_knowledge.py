"""Store protected interview and rule history."""

from alembic import op
from app.schema_b04 import table

revision = "0008_knowledge"
down_revision = "0007_documents"


def upgrade():
    pg = op.get_context().dialect.name == "postgresql"
    table("loreact_private" if pg else None).create(op.get_bind())
    if pg:
        op.execute("ALTER TABLE loreact_private.knowledge ENABLE ROW LEVEL SECURITY")
        op.execute("""CREATE POLICY scoped ON loreact_private.knowledge
            USING (org=nullif(current_setting('loreact.org',true),''))
            WITH CHECK (org=nullif(current_setting('loreact.org',true),''))""")
        op.execute("REVOKE ALL ON loreact_private.knowledge FROM PUBLIC")


def downgrade():
    raise RuntimeError("Restore the matching application and verified database backup.")
