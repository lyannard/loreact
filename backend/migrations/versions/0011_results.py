"""Protected result versions and independent adjudication."""

from alembic import op
from app.schema_b07 import tables

revision = "0011_results"
down_revision = "0010_processing"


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
        op.execute("""CREATE POLICY arbitration ON loreact_private.result_disputes FOR SELECT
           USING (current_setting('loreact.mode',true)='staff' AND NOT loreact_private.active_member(org))""")
        op.execute("""CREATE FUNCTION loreact_private.expired_results() RETURNS text
            LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
            SELECT j.org FROM loreact_private.reserved_jobs j
            JOIN loreact_private.job_runs r ON j.org=r.org AND j.id=r.job
            JOIN loreact_private.job_quotes q ON q.org=j.org AND q.id=j.quote
            WHERE j.finished IS NOT NULL AND octet_length(r.payload)>0 AND
              j.finished+coalesce((q.contract::jsonb->>'retentionDays')::integer,90)*86400<=extract(epoch from now())
            ORDER BY j.finished LIMIT 1 $$""")
        op.execute(
            "REVOKE ALL ON FUNCTION loreact_private.expired_results() FROM PUBLIC"
        )


def downgrade():
    raise RuntimeError("Restore matched backups including keys and financial journal.")
