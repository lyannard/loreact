"""Encrypted job checkpoints, human reviews and delivery outbox."""

from alembic import op
from app.schema_b06 import tables

revision = "0010_processing"
down_revision = "0009_reservations"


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
    if not pg:
        return
    # Skip queued work for a tenant with an active lease, but never block expiry cleanup.
    op.execute("""CREATE OR REPLACE FUNCTION loreact_private.next_budget() RETURNS text
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
        SELECT org FROM (
            SELECT org,expires AS due FROM loreact_private.job_quotes WHERE state='Open'
            UNION ALL SELECT org,deadline FROM loreact_private.reserved_jobs WHERE state IN ('Queued','Review')
            UNION ALL SELECT d.org,CASE WHEN d.state='leased' THEN d.lease_until ELSE d.available END
            FROM loreact_private.dispatch d WHERE d.topic='budget.check' AND d.kind='job'
            AND d.state IN ('ready','leased') AND NOT EXISTS(
                SELECT 1 FROM loreact_private.dispatch busy WHERE busy.org=d.org AND busy.topic=d.topic
                AND busy.state='leased' AND busy.lease_until>extract(epoch from now()))
        ) pending WHERE due<=extract(epoch from now()) ORDER BY due,org LIMIT 1 $$""")
    functions = {
        "next_review()": """SELECT org FROM (
          SELECT org,due FROM loreact_private.review_tasks WHERE state IN ('Open','Submitted') AND NOT escalated
          UNION ALL SELECT org,available FROM loreact_private.review_notices WHERE delivery IN ('pending','sending')
        ) due_items WHERE due<=extract(epoch from now()) ORDER BY due,org LIMIT 1""",
        "review_owner()": """SELECT owner FROM loreact_private.organizations WHERE id=current_setting('loreact.org',true)""",
        "review_recipient(text)": """SELECT p.email FROM loreact_private.review_notices n
          JOIN loreact_private.memberships m ON m.org=n.org AND m."user"=n.recipient
          JOIN loreact_private.loreact_profiles p ON p.id=m."user"
          WHERE n.org=current_setting('loreact.org',true) AND n.id=$1 AND n.delivery='sending'
          AND p.notifications AND p.deletion_requested_at IS NULL AND p.deletion_started_at IS NULL""",
    }
    for name, body in functions.items():
        op.execute(
            f"""CREATE FUNCTION loreact_private.{name} RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$ {body} $$"""
        )
        op.execute(f"REVOKE ALL ON FUNCTION loreact_private.{name} FROM PUBLIC")


def downgrade():
    raise RuntimeError("Restore a matching database, application and encryption keys.")
