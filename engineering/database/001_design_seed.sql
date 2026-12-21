-- DESIGN SEED ONLY. Not run against PostgreSQL in this handoff. Extend to all tables in 05_DATA_MODEL.md,
-- review RLS and role grants, generate Alembic migrations, test actual concurrent transactions before use.
BEGIN;
CREATE SCHEMA IF NOT EXISTS loreact;
REVOKE ALL ON SCHEMA loreact FROM PUBLIC;
CREATE TABLE loreact.workspaces (id uuid PRIMARY KEY, company text NOT NULL, created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE loreact.memberships (workspace_id uuid NOT NULL REFERENCES loreact.workspaces(id), user_id uuid NOT NULL, role text NOT NULL CHECK(role IN ('employee','expert','finance','administrator')), active boolean NOT NULL DEFAULT true, PRIMARY KEY(workspace_id,user_id));
CREATE TABLE loreact.documents (workspace_id uuid NOT NULL REFERENCES loreact.workspaces(id), id uuid NOT NULL, sha256 text NOT NULL CHECK(sha256 ~ '^[0-9a-f]{64}$'), object_key text NOT NULL UNIQUE, bytes bigint NOT NULL CHECK(bytes>0), mime text NOT NULL, PRIMARY KEY(workspace_id,id));
CREATE TABLE loreact.rule_versions (workspace_id uuid NOT NULL REFERENCES loreact.workspaces(id), id uuid NOT NULL, family_id uuid NOT NULL, version integer NOT NULL CHECK(version>0), definition jsonb NOT NULL, definition_hash text NOT NULL CHECK(definition_hash ~ '^[0-9a-f]{64}$'), status text NOT NULL CHECK(status IN ('draft','tested','active','retired')), PRIMARY KEY(workspace_id,id), UNIQUE(workspace_id,family_id,version));
CREATE TABLE loreact.quotes (workspace_id uuid NOT NULL REFERENCES loreact.workspaces(id), id uuid NOT NULL, document_id uuid NOT NULL, rule_version_id uuid NOT NULL, actor_id uuid NOT NULL, unit_fee bigint NOT NULL CHECK(unit_fee>=0), max_rows integer NOT NULL CHECK(max_rows BETWEEN 1 AND 200), max_amount bigint GENERATED ALWAYS AS (unit_fee*max_rows) STORED, acceptance_contract jsonb NOT NULL, expires_at timestamptz NOT NULL, PRIMARY KEY(workspace_id,id), FOREIGN KEY(workspace_id,document_id) REFERENCES loreact.documents(workspace_id,id), FOREIGN KEY(workspace_id,rule_version_id) REFERENCES loreact.rule_versions(workspace_id,id), FOREIGN KEY(workspace_id,actor_id) REFERENCES loreact.memberships(workspace_id,user_id));
CREATE TABLE loreact.jobs (workspace_id uuid NOT NULL REFERENCES loreact.workspaces(id), id uuid NOT NULL, quote_id uuid NOT NULL, state text NOT NULL CHECK(state IN ('queued','processing','needs_review','awaiting_acceptance','failed','settled','cancelled')), version bigint NOT NULL DEFAULT 1 CHECK(version>0), cancel_requested boolean NOT NULL DEFAULT false, PRIMARY KEY(workspace_id,id), UNIQUE(workspace_id,quote_id), FOREIGN KEY(workspace_id,quote_id) REFERENCES loreact.quotes(workspace_id,id));
CREATE TABLE loreact.credit_accounts (workspace_id uuid PRIMARY KEY REFERENCES loreact.workspaces(id), available bigint NOT NULL DEFAULT 0 CHECK(available>=0), reserved bigint NOT NULL DEFAULT 0 CHECK(reserved>=0));
CREATE TABLE loreact.reservations (workspace_id uuid NOT NULL, job_id uuid NOT NULL, amount bigint NOT NULL CHECK(amount>=0), state text NOT NULL CHECK(state IN ('held','settled','released')), PRIMARY KEY(workspace_id,job_id), FOREIGN KEY(workspace_id,job_id) REFERENCES loreact.jobs(workspace_id,id));
CREATE TABLE loreact.result_versions (workspace_id uuid NOT NULL, id uuid NOT NULL, job_id uuid NOT NULL, version bigint NOT NULL CHECK(version>0), digest text NOT NULL CHECK(digest ~ '^[0-9a-f]{64}$'), eligible_count integer NOT NULL CHECK(eligible_count BETWEEN 0 AND 200), PRIMARY KEY(workspace_id,id), UNIQUE(workspace_id,job_id,version), UNIQUE(workspace_id,job_id,id), FOREIGN KEY(workspace_id,job_id) REFERENCES loreact.jobs(workspace_id,id));
CREATE TABLE loreact.settlements (workspace_id uuid NOT NULL, id uuid NOT NULL, job_id uuid NOT NULL, result_version_id uuid NOT NULL, amount bigint NOT NULL CHECK(amount>=0), actor_id uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(workspace_id,id), UNIQUE(workspace_id,job_id), FOREIGN KEY(workspace_id,job_id,result_version_id) REFERENCES loreact.result_versions(workspace_id,job_id,id), FOREIGN KEY(workspace_id,actor_id) REFERENCES loreact.memberships(workspace_id,user_id));
CREATE TABLE loreact.ledger (workspace_id uuid NOT NULL REFERENCES loreact.credit_accounts(workspace_id), id uuid NOT NULL, operation_key text NOT NULL, available_delta bigint NOT NULL, reserved_delta bigint NOT NULL, kind text NOT NULL CHECK(kind IN ('demo_deposit','deposit','reserve','settle','release','refund')), reference_id uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(workspace_id,id), UNIQUE(workspace_id,operation_key));
CREATE TABLE loreact.worker_tasks (workspace_id uuid NOT NULL, id uuid NOT NULL, job_id uuid NOT NULL, state text NOT NULL CHECK(state IN ('queued','leased','done','failed')), attempts integer NOT NULL DEFAULT 0, fence bigint NOT NULL DEFAULT 0, lease_until timestamptz, run_after timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(workspace_id,id), FOREIGN KEY(workspace_id,job_id) REFERENCES loreact.jobs(workspace_id,id));
CREATE INDEX worker_ready_idx ON loreact.worker_tasks(state,run_after,lease_until);
-- Defense-in-depth deny-by-default until reviewed runtime policies/grants exist.
DO $$ DECLARE t text; BEGIN
 FOR t IN SELECT tablename FROM pg_tables WHERE schemaname='loreact' LOOP
  EXECUTE format('ALTER TABLE loreact.%I ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE loreact.%I FORCE ROW LEVEL SECURITY',t);
  EXECUTE format('REVOKE ALL ON loreact.%I FROM PUBLIC',t);
 END LOOP;
END $$;
-- No runtime grants/policies intentionally: create least-privileged roles and explicit tenant policies in next migration.
-- Append-only ledger, immutable rule/result payloads, actual approval gates, idempotency/outbox, profile/session,
-- review/evidence/preview/entitlement/refund tables and transaction functions are implementation tasks, not present here.
COMMIT;
