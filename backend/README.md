# Loreact B07 | Protected results and delivery

[Setup, API, upgrade and test plan](../docs/B07.md) · [Route inventory](../engineering/contracts/b07.json)

Run Start-B07.cmd for the local pilot. Database head is 0011_results. Results now require explicit finance approval of the reviewed version. Export access is checked separately. Paid settlement uses isolated tests only. Live funding and accounting remain in B08. Earlier release notes follow.

---

# Loreact B06 | Processing and human review

[Run, test and configure B06](../docs/B06.md) · [Route inventory](../engineering/contracts/b06.json)

Start-B06.cmd runs the local pilot. Database head is 0010_processing. Registered jobs now resume from encrypted checkpoints, route exceptions to people and require current review decisions. Processing uses isolated table parsing and deterministic rules. External delivery, live credentials and commercial settlement still require later validation. Prior release notes follow.

---

# Loreact B05 | Quotes and reservations

[Setup, permissions, API and tests](../docs/B05.md) · [Route inventory](../engineering/contracts/b05.json)

Run Start-B05.cmd for the local zero-fee pilot. Database head is 0009_reservations. A human approves a server-priced quote before automatic checks. Review and cancellation are separate actions. Live services, commercial settlement and payment collection remain outside this release. Earlier notes follow.

---

# Loreact B04 | Expert interviews and verified rules

[Run locally, test and configure B04](../docs/B04.md). Database head is 0008_knowledge. Start-B04.cmd runs the guided interview and rule workflow with synthetic accounts. Model and speech providers are opt-in. Prior release notes follow.

---

# Loreact B03 | Private document intake

Use the [B03 setup, API and verification guide](../docs/B03.md). Start-B03.cmd launches the local stack with synthetic identity and test inspection. Database head is 0007_documents. The notes below describe earlier releases.

---

# Loreact B02

Start with [B02 setup and staging](../docs/B02.md). Use Start-B02.cmd for a local test inbox. For real accounts configure Supabase, PostgreSQL and HTTPS as described in the guide. The database head is 0006_identity_flows. Earlier release notes below are historical.

# B00 • Local development

Read the [current setup and verification guide](../docs/B00.md) first. Windows users can run Start-B00.cmd from the extracted project. Use synthetic data only. No Supabase credentials are required. The other launchers and notes below describe earlier workflows.

---

# Phase 9 upgrade

Read [Phase 9](../docs/PHASE9.md) and [Windows setup](../docs/PHASE8.md). The current revision remains 0004_workflows.

# Loreact backend | Identity and organizations

Read [Phase 6 setup and limits](../docs/PHASE6.md) first. The server runs FastAPI, SQLAlchemy, Alembic revision `0002_workspace` and Supabase Auth. Registration requires verified email and operator policies. Signed-in users can manage organizations, capture written interviews, approve rules, submit mapped supplier records and assign work. All workspace routes use the identity service. The standalone demo runs separately.

The automated HTTP tests use SQLite with the Supabase boundary simulated. PostgreSQL migration SQL was checked separately. Live provider integration, production deployment, MFA and an independent security review remain outstanding. There is no live AI or financial service. Deletion requests require operator follow-up. Registration defaults to closed.

## Prerequisites

- Python 3.12 (Docker target; tests in this environment ran with Python 3.13.5).
- Dedicated PostgreSQL database and restricted application DB role. Do not use your Supabase service-role key as an application DB password. Prefer a separate database from exposed PostgREST schemas. If using the Supabase PostgreSQL instance, use an isolated schema/database configuration, verify all Data API roles have no access, and test the migration against it. The initial migration creates the private `loreact_private` schema and revokes access from PUBLIC and the known anon/authenticated API roles. Do not expose this schema via the Data API. The application DB owner can access its own tables; do not grant that role to browser clients.
- Supabase Auth project with email confirmation enabled. Enable the email/password provider. Configure confirmation and recovery email templates to include `{{ .Token }}` (numeric one-time code), not only a redirect link. Configure custom SMTP for real public signup. Set OTP expiry and rate limits appropriately; provider-side anti-abuse controls are also necessary. Do not assume the built-in email provider can send to public users. See links below.
- Real operator-approved Terms and Privacy Policy files, UTF-8 text, a policy version, and an accountable operator with deletion-request procedures. The historical preview policies are NOT approved commercial terms.

## Start locally

From the project root:

```sh
cd backend
python -m venv .venv
# POSIX
source .venv/bin/activate
# Windows PowerShell instead: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r requirements-test.txt
# POSIX: cp .env.example .env
# Windows: Copy-Item .env.example .env
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Fill `.env` privately: exact `PUBLIC_BASE_URL` (e.g. `http://localhost:8000`, no trailing slash), `DATABASE_URL`, Supabase project origin and publishable/anon key, independent encryption and CSRF secrets, policy files/version. Set `REGISTRATION_ENABLED=true` only after preparing policies and provider confirmation settings. Use the same hostname in browser as the configured origin. Set PostgreSQL TLS certificate validation (`sslmode=verify-full` and the provider CA) for remote databases. Test connections before applying schema. Do not commit `.env` or expose database/admin credentials.

```sh
python -m alembic upgrade head
python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

Open http://localhost:8000 (or the configured origin). Select Get started, create an account, verify the email code, then edit the profile. Existing unconfirmed users can use the verify/resend page. Open the workspace after confirming your policies. Do not run `python -m http.server` for real authentication; that is the separate historical local demo only.

## Tests

```sh
python -m pytest -q
python -m alembic upgrade head --sql > migration-review.sql
```

The second command requires configured environment variables; SQL output is a review artifact, not a live PostgreSQL test. Tests are isolated in temporary SQLite files and inject a fake HTTP transport ONLY via the test harness. Runtime has no mock-provider mode, no sample passwords, and does not fall back to demo. For live acceptance use a dedicated staging Supabase project and database; never point automated tests at customer data. Verify signup mail, wrong/expired/replayed OTP, recovery mail, duplicate address behavior, profile persistence after restart, password revocation, separate accounts, direct API/table access denial, session expiry, rate limits, proxy/IP trust and HTTPS cookies. Confirm provider confirmation behavior and inspect provider logs without exposing credentials.

## Deploy

Build from repository root: `docker build -f backend/Dockerfile -t loreact-phase6 .`. Mount policies read-only, inject environment through a secret manager, run migrations as a separate release step, then run the image behind a TLS reverse proxy. Set `APP_ENV=production` and exact HTTPS origin. Configure trusted proxy addresses explicitly; do not trust arbitrary forwarded headers. Restrict inbound access to the proxy, cap request sizes and rates there, disable query/body/token logging and add monitoring, backups and restore drills. The application uses an opaque session cookie, hashes identifiers and encrypts provider access tokens; access token refresh is deliberately not implemented. Plan secret rotation to invalidate existing sessions. Liveness `/health/live`; readiness `/health/ready` checks schema revision, not provider availability.

## Deletion and privacy operations

`POST /api/v1/account/delete` requires current-password reauthentication and literal `DELETE`, records request time, returns HTTP 202. It does not pretend to delete the account. Before public launch, implement an auditable operator process with identity verification, retention/ownership checks, revocation, deletion at Supabase Auth and application data erasure, plus retry/reconciliation. Until then keep registration limited to authorized staging testers. Never delete a shared workspace simply because an individual requests deletion. To process a staging request manually, take the application offline, verify the request in the database, delete the exact user from the Supabase Auth admin dashboard, verify it is gone, then remove the corresponding local profile and cascading sessions in a transaction. Record minimal required evidence separately under the applicable retention policy. Do not use this manual method once workspace-owned data exists without updating the retention model.

## References

- https://supabase.com/docs/guides/auth/passwords
- https://supabase.com/docs/guides/auth/auth-email-templates
- https://supabase.com/docs/guides/auth/auth-smtp
- https://supabase.com/docs/guides/auth/rate-limits
- https://supabase.com/docs/guides/security/production-checklist
- https://supabase.com/docs/guides/auth/managing-user-data
