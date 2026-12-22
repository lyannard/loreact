"""Tenant-scoped quotes, jobs, balances and immutable hold movements."""

from alembic import op
from app.schema_b05 import tables

revision = "0009_reservations"
down_revision = "0008_knowledge"


def upgrade():
    pg = op.get_context().dialect.name == "postgresql"
    for table in tables("loreact_private" if pg else None):
        table.create(op.get_bind())
        if pg:
            name = "loreact_private." + table.name
            op.execute(f"ALTER TABLE {name} ENABLE ROW LEVEL SECURITY")
            op.execute(f"""CREATE POLICY scoped ON {name}
                USING (org=nullif(current_setting('loreact.org',true),''))
                WITH CHECK (org=nullif(current_setting('loreact.org',true),''))""")
            op.execute(f"REVOKE ALL ON {name} FROM PUBLIC")
    if pg:
        op.execute("""CREATE FUNCTION loreact_private.next_budget() RETURNS text
            LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
            SELECT org FROM (
              SELECT org,expires AS due FROM loreact_private.job_quotes WHERE state='Open'
              UNION ALL SELECT org,deadline FROM loreact_private.reserved_jobs WHERE state IN ('Queued','Review')
              UNION ALL SELECT org,CASE WHEN state='leased' THEN lease_until ELSE available END
              FROM loreact_private.dispatch WHERE topic='budget.check' AND kind='job'
              AND state IN ('ready','leased')
            ) pending WHERE due<=extract(epoch from now()) ORDER BY due,org LIMIT 1 $$""")
        op.execute("REVOKE ALL ON FUNCTION loreact_private.next_budget() FROM PUBLIC")


def downgrade():
    raise RuntimeError("Restore matched database, keys and application backup.")
