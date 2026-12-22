"""Run as migration owner after 0011. Grant capabilities to dedicated NOLOGIN groups."""

import os
import re

from sqlalchemy import create_engine, text


def provision(conn, prefix="loreact"):
    if not re.fullmatch("[a-z][a-z0-9_]{1,38}", prefix):
        raise ValueError("Invalid role prefix")
    api, worker, reporter = (prefix + "_" + name for name in ("api", "worker", "reporter"))
    sql = conn.exec_driver_sql
    for role in (api, worker, reporter):
        current = conn.execute(
            text(
                "SELECT rolcanlogin OR rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb FROM pg_roles WHERE rolname=:role"
            ),
            {"role": role},
        ).scalar_one_or_none()
        if current is None:
            sql(f"CREATE ROLE {role} NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS")
        elif current:
            raise ValueError("Use dedicated unprivileged group roles")
        sql(f"REVOKE ALL ON ALL TABLES IN SCHEMA loreact_private FROM {role}")
        sql(f"GRANT USAGE ON SCHEMA loreact_private TO {role}")
        sql(f"GRANT SELECT ON public.loreact_alembic_version TO {role}")
    sql(f"""GRANT SELECT,INSERT,UPDATE,DELETE ON
        loreact_private.loreact_sessions,loreact_private.loreact_rate_windows,
        loreact_private.memberships,loreact_private.invitations,loreact_private.work_items TO {api}""")
    sql(f"""GRANT SELECT,INSERT,UPDATE ON loreact_private.loreact_profiles,
        loreact_private.organizations,loreact_private.support_cases,loreact_private.request_claims TO {api}""")
    sql(f"GRANT SELECT,INSERT,DELETE ON loreact_private.auth_flows TO {api}")
    sql(f"GRANT SELECT,INSERT,DELETE ON loreact_private.member_grants TO {api}")
    sql(f"""GRANT SELECT,INSERT ON loreact_private.org_audit,loreact_private.support_events,
        loreact_private.tenant_controls,loreact_private.dispatch,loreact_private.private_objects TO {api}""")
    sql(f"""GRANT EXECUTE ON FUNCTION loreact_private.invite_target(text),loreact_private.code_used(text),
        loreact_private.staff_totals(),loreact_private.active_member(text) TO {api}""")
    sql(f"GRANT SELECT,INSERT,UPDATE ON loreact_private.sources,loreact_private.knowledge TO {api}")
    sql(f"GRANT SELECT,INSERT ON loreact_private.source_maps TO {api}")
    sql(f"GRANT SELECT,INSERT ON loreact_private.source_exports TO {worker}")
    sql(f"GRANT SELECT,UPDATE ON loreact_private.sources TO {worker}")
    sql(f"GRANT SELECT,INSERT,UPDATE ON loreact_private.job_runs,loreact_private.review_tasks,loreact_private.review_notices TO {api}, {worker}")
    sql(f"GRANT SELECT ON loreact_private.source_maps TO {worker}")
    sql(f"GRANT EXECUTE ON FUNCTION loreact_private.next_review(),loreact_private.review_owner(),loreact_private.review_recipient(text) TO {worker}")
    sql(f"GRANT SELECT,INSERT ON loreact_private.result_samples,loreact_private.result_versions TO {api}, {worker}")
    sql(f"GRANT SELECT,INSERT ON loreact_private.result_sales,loreact_private.result_remedies,loreact_private.result_downloads,loreact_private.result_disputes TO {api}")
    sql(f"GRANT UPDATE(used) ON loreact_private.result_downloads TO {api}")
    sql(f"GRANT UPDATE(reviewer,decision,resolved,reason) ON loreact_private.result_disputes TO {api}")
    sql(f"GRANT SELECT,UPDATE(evidence,reason) ON loreact_private.result_disputes TO {worker}")
    sql(f"GRANT UPDATE(payload) ON loreact_private.result_versions TO {worker}")
    sql(f"GRANT EXECUTE ON FUNCTION loreact_private.expired_results(),loreact_private.active_member(text) TO {worker}")
    sql(f"GRANT SELECT,INSERT ON loreact_private.credit_entries TO {api}, {worker}")
    sql(f"GRANT SELECT,UPDATE ON loreact_private.credit_accounts TO {api}, {worker}")
    sql(f"GRANT SELECT,INSERT ON loreact_private.job_quotes,loreact_private.reserved_jobs TO {api}")
    sql(f"GRANT SELECT ON loreact_private.job_quotes,loreact_private.reserved_jobs TO {worker}")
    sql(f"GRANT UPDATE(state) ON loreact_private.job_quotes TO {api}, {worker}")
    sql(f"GRANT UPDATE(state,deadline,counts,finished,closed_by,reason,frozen) ON loreact_private.reserved_jobs TO {api}, {worker}")
    sql(f"GRANT EXECUTE ON FUNCTION loreact_private.next_budget() TO {worker}")
    sql(f"GRANT DELETE ON loreact_private.private_objects TO {worker}, {api}")
    sql(f"GRANT EXECUTE ON FUNCTION loreact_private.next_document() TO {worker}")
    sql(f"GRANT EXECUTE ON FUNCTION loreact_private.next_change() TO {worker}")
    sql(f"GRANT SELECT,INSERT,UPDATE ON loreact_private.workspace_heads TO {worker}")
    sql(f"GRANT SELECT ON loreact_private.workspace_heads TO {reporter}")
    sql(f"GRANT SELECT,UPDATE ON loreact_private.dispatch TO {worker}")
    sql(f"GRANT SELECT,INSERT ON loreact_private.consumer_receipts TO {worker}")
    sql(f"GRANT SELECT ON loreact_private.tenant_controls,loreact_private.private_objects TO {worker}")
    sql(f"GRANT SELECT(org,version,event,created) ON loreact_private.org_audit TO {reporter}")


def check_runtime(conn):
    if conn.dialect.name != "postgresql":
        raise RuntimeError("Hosted runtime requires PostgreSQL")
    restricted = conn.scalar(
        text("""SELECT NOT (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb)
        AND NOT has_schema_privilege('loreact_private','CREATE')
        AND NOT has_table_privilege('loreact_private.org_audit','UPDATE,DELETE,TRUNCATE')
        AND has_table_privilege('loreact_private.org_audit','INSERT')
        AND (SELECT count(*)=31 AND bool_and(row_security_active(c.oid))
             FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
             WHERE n.nspname='loreact_private' AND c.relname IN
             ('organizations','memberships','invitations','work_items','org_audit',
             'support_cases','support_events','member_grants','dispatch','private_objects','request_claims','consumer_receipts','workspace_heads','tenant_controls','sources','source_maps','source_exports','knowledge','credit_accounts','job_quotes','reserved_jobs','credit_entries','job_runs','review_tasks','review_notices','result_samples','result_versions','result_sales','result_downloads','result_disputes','result_remedies'))
        FROM pg_roles WHERE rolname=current_user""")
    )
    if not restricted:
        raise RuntimeError("Use a restricted API login with all tenant policies active")


if __name__ == "__main__":
    engine = create_engine(os.environ["MIGRATION_DATABASE_URL"])
    with engine.begin() as conn:
        provision(conn)
    engine.dispose()
    print("Provisioned groups. Grant each to its own runtime login.")
