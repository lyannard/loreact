"""Add tenant controls without rewriting legacy business records."""

from alembic import op
from app.schema_b01 import tables

revision = "0005_boundaries"
down_revision = "0004_workflows"
branch_labels = depends_on = None

schema = "loreact_private"
actor = "nullif(current_setting('loreact.actor', true),'')"
tenant = "nullif(current_setting('loreact.org', true),'')"
staff = "current_setting('loreact.mode', true)='staff'"
policies = {
    "organizations": f"id={tenant}",
    "memberships": f"org={tenant}",
    "invitations": f"org={tenant}",
    "work_items": f"org={tenant} AND loreact_private.active_member(org)",
    "org_audit": f"org={tenant}",
    "support_cases": f"(org={tenant} OR {staff})",
    "support_events": f"({staff} OR (actor={actor} AND (ticket IS NULL OR EXISTS (SELECT 1 FROM loreact_private.support_cases c WHERE c.id=ticket AND c.org={tenant}))))",
    "request_claims": f"actor={actor} AND (org IS NULL OR org={tenant} OR ({tenant} IS NULL AND route IN ('create','join')))",
    **{
        name: f"org={tenant}"
        for name in (
            "member_grants",
            "private_objects",
            "tenant_controls",
            "dispatch",
            "consumer_receipts",
            "workspace_heads",
        )
    },
}


def upgrade():
    pg = op.get_context().dialect.name == "postgresql"
    ns = schema if pg else None
    bind = op.get_bind()
    for table in tables(ns):
        table.create(bind)
    prefix = schema + "." if pg else ""
    op.execute(f"INSERT INTO {prefix}tenant_controls(org) SELECT id FROM {prefix}organizations")
    for name, cols in (
        ("work_items", ["org", "kind", "created", "id"]),
        ("memberships", ["user", "org"]),
        ("support_cases", ["org", "updated", "id"]),
        ("org_audit", ["org", "created"]),
    ):
        op.create_index("ix_b01_" + name, name, cols, schema=ns)
    if not pg:
        return
    op.execute(
        "CREATE INDEX ix_pending_change ON loreact_private.dispatch(available,created,id) WHERE kind='outbox' AND state IN ('leased','ready')"
    )
    # Only narrow, parameterized lookups cross the workspace boundary. No caller-supplied SQL.
    for declaration, returns, query in [
        (
            "next_change()",
            "text",
            """SELECT org FROM loreact_private.dispatch
            WHERE kind='outbox' AND topic='workspace.changed' AND
            ((state='ready' AND available<=extract(epoch FROM now())) OR
            (state='leased' AND lease_until<=extract(epoch FROM now())))
            ORDER BY available,created,id LIMIT 1""",
        ),
        (
            "active_member(p_org text)",
            "boolean",
            f"""SELECT EXISTS(SELECT FROM loreact_private.memberships m WHERE m.org=p_org AND m."user"={actor})""",
        ),
        (
            "invite_target(p_code text)",
            "text",
            f"""SELECT o.id FROM loreact_private.organizations o
          JOIN loreact_private.invitations i ON i.org=o.id
          JOIN loreact_private.loreact_profiles p ON p.id={actor} AND lower(p.email)=i.email
          WHERE o.code=p_code AND NOT o.locked AND i.expires>extract(epoch from now())""",
        ),
        (
            "code_used(p_code text)",
            "boolean",
            "SELECT EXISTS(SELECT 1 FROM loreact_private.organizations WHERE code=p_code)",
        ),
        (
            "staff_totals()",
            "TABLE(organizations bigint, jobs bigint)",
            f"""SELECT (SELECT count(*) FROM loreact_private.organizations),
                    (SELECT count(*) FROM loreact_private.work_items WHERE kind='job')
                    WHERE {staff}""",
        ),
    ]:
        op.execute(f"""CREATE FUNCTION loreact_private.{declaration} RETURNS {returns}
          LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$ {query} $$""")
        op.execute(f"REVOKE ALL ON FUNCTION loreact_private.{declaration} FROM PUBLIC")
    for name, rule in policies.items():
        target = f"{schema}.{name}"
        op.execute(f"ALTER TABLE {target} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY scoped ON {target} USING ({rule}) WITH CHECK ({rule})")
    op.execute(f"""CREATE POLICY my_memberships ON loreact_private.memberships FOR SELECT
                   USING ({tenant} IS NULL AND "user"={actor})""")
    op.execute(f"""CREATE POLICY my_directory ON loreact_private.organizations FOR SELECT
                   USING ({tenant} IS NULL AND EXISTS (
                   SELECT 1 FROM loreact_private.memberships m WHERE m.org=organizations.id AND m."user"={actor}))""")
    op.execute("REVOKE ALL ON ALL TABLES IN SCHEMA loreact_private FROM PUBLIC")
    for role in ("anon", "authenticated"):
        op.execute(f"""DO $$ BEGIN IF EXISTS (SELECT FROM pg_roles WHERE rolname='{role}') THEN
          REVOKE ALL ON SCHEMA loreact_private FROM {role};
          REVOKE ALL ON ALL TABLES IN SCHEMA loreact_private FROM {role};
          REVOKE ALL ON ALL FUNCTIONS IN SCHEMA loreact_private FROM {role};
          END IF; END $$""")


def downgrade():
    raise RuntimeError(
        "Preserve audit and request history. Restore a verified pre-upgrade backup offline."
    )
