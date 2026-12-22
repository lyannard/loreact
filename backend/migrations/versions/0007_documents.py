"""Private intake and immutable approvals."""
from alembic import op
from app.schema_b03 import tables

revision = "0007_documents"
down_revision = "0006_identity_flows"


def upgrade():
    pg = op.get_context().dialect.name == "postgresql"
    for table in tables("loreact_private" if pg else None):
        table.create(op.get_bind())
        if pg:
            obj = "loreact_private." + table.name
            op.execute(f"ALTER TABLE {obj} ENABLE ROW LEVEL SECURITY")
            op.execute(f"""CREATE POLICY scoped ON {obj}
                USING (org=nullif(current_setting('loreact.org',true),''))
                WITH CHECK (org=nullif(current_setting('loreact.org',true),''))""")
            op.execute(f"REVOKE ALL ON {obj} FROM PUBLIC")
    if pg:
        op.execute("""CREATE FUNCTION loreact_private.next_document() RETURNS text
            LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
            SELECT org FROM (
              SELECT org, expires AS due FROM loreact_private.sources
              WHERE state IN ('initiated','receiving','quarantined','scanning','parsing')
                AND expires <= extract(epoch from now())
              UNION ALL
              SELECT org, CASE WHEN state='leased' THEN lease_until ELSE available END
              FROM loreact_private.dispatch WHERE kind='job' AND topic='source.scan'
                AND ((state='ready' AND available <= extract(epoch from now()))
                OR (state='leased' AND lease_until <= extract(epoch from now())))
            ) pending ORDER BY due LIMIT 1 $$""")
        op.execute("REVOKE ALL ON FUNCTION loreact_private.next_document() FROM PUBLIC")


def downgrade():
    raise RuntimeError("Restore the matching application and verified database backup.")
