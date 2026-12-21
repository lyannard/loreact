# Loreact production roadmap

21 December 2026 • From the Phase 9 source package to public registration and paid delivery

Use this roadmap with the backend build specification. It keeps the B00–B10 numbering. The decisions here update authentication, deployment and demo parity. Each stage ends in an observable test. This is a plan. No deployment, provider account or live payment has been created.

## Starting point

The reviewed source archive has SHA-256 ec20748ad9be91461a70d340f95b7196c286145e041bc19c904acc168924b7fa. The backend has a FastAPI application factory, Alembic revision 0004_workflows, a server-side Supabase email adapter, organization commands and manual work items. The root site and frontend_phase1 contain different entry pages. The registered workflow can return mapped rows in a workspace snapshot and record approval without a charge. These behaviors need a migration path before selling access to results.

Preserve the existing homepage, visual design and historic user data. The first supported job is non-safety-critical manufacturing component data. Start with fasteners, one digital CSV, XLSX or selectable-text PDF per job and 200 candidate records. Provide explicit errors for unsupported scans. Further formats need their own validation tests.

## Architecture decisions

| Component | Implement first | Production decision |
|---|---|---|
| Homepage and application | One shared HTML, CSS and JavaScript build with separate real and demo entry configurations | Vercel-ready static output. Publish only allowlisted assets. Keep a portable static build for another commercial host. |
| HTTP API | Keep FastAPI, SQLAlchemy and Alembic | Run on an always-on container host alongside separate worker and scheduler processes. Use a tested same-origin API route from the app, or serve the registered app directly from FastAPI if proxy tests fail. |
| Identity | Existing Supabase Auth adapter plus Google OAuth and step-up verification | Configure Supabase confirmation, recovery, custom SMTP and exact redirects. Keep provider sessions server-side. |
| Data | Local PostgreSQL, a private object adapter and explicit test fixtures | Supabase PostgreSQL and private Storage buckets. Separate quarantine, approved sources and exports. |
| Jobs | PostgreSQL queue, leases and transactional outbox | Separate parser, worker, scheduler and isolated inference processes. No Redis dependency initially. |
| AI and speech | Evaluate llama.cpp, whisper.cpp and a compatible TTS engine locally | Choose model weights and voices with approved commercial licenses. Benchmark on target hardware. Keep typed input available. |
| Email and payments | Local mail capture, sandbox notification fixtures and gateway contracts | Resend SMTP candidate and Midtrans hosted checkout for IDR. Confirm availability, merchant eligibility and fees. |

The UI talks to the API. Only the API and restricted workers can authorize access to customer records. Use direct, short-lived, scoped upload grants to private quarantine for large files or stream directly to the backend. The API owns finalization and scanning. Voice can connect directly to a dedicated secure WebSocket endpoint using short-lived session tickets. Keep long-running work out of the web request cycle.

## Shared screens and isolated accounts

Use one canonical sign-in screen with Log in and Sign up tabs. Preserve old URLs as links to the right state. Render the same templates on the demo origin. Default to real sign-in. An explicit Try demo action opens the isolated sample workspace. Never copy the email, password or session during a mode change. Never use a query flag to bypass server authorization.

| Action | Registered user | Demo user |
|---|---|---|
| Sign up | Accept current terms, submit email and password, then verify the code sent to that mailbox | Use a sample identity and a local demonstration code. Never collect real credentials. |
| Log in | Email and password or Google. Enforce verification and configured MFA. Resume the real workspace. | Open a sample account. No provider calls or shared cookies. |
| Recovery | Email a fresh recovery code, verify it for recovery only, change password and revoke old sessions | Simulate recovery locally. |
| Onboarding and invitations | Save real answers. Validate the invite and company code server-side. | Run the same steps against fictional organizations. |
| Interviews, rules and jobs | Store the actual answers, evidence, versions and assignments | Exercise the same controls with isolated fixtures or sandbox computation. |
| Billing, email and ERP | Authorized real effects only after activation | Show equivalent outcomes in a sandbox. No real money, outbound email or external writes. |
| Sign out and reset | End the server session. Data persists under the account. | Clear the sample session. Reset only the sample workspace. |

The feature list, navigation, validation, role restrictions and success and failure screens must match for equivalent roles. The demo can identify itself and use sample data. Real users start with empty lists and real balances. Never silently put them into demo when a provider fails. Test mode separation in both directions with the same browser and two tabs.

## B00 • Reproduce the baseline and prepare hosting

1. Run the existing Python, Node and browser tests. Record the source revision, direct routes, workspace actions, supported roles and current failures. Create one row per feature and role in a parity checklist.
2. Build a local stack with API, database, worker, scheduler, mail capture and isolated substitutes. Pin dependencies. Add CI, migration checks, secret scanning and a redacted configuration validator.
3. Generate separate app and demo static outputs from shared components. Include a Vercel project configuration, build command, output directory, explicit routes, security headers and preview settings. Exclude repository files, backend code, fixtures, private policies and environment files.
4. Keep the FastAPI static allowlist and login redirects working during migration. A static workspace shell must render no private data before session validation. Disable authenticated response caching.

**Pass when** a clean checkout starts locally without customer credentials, the original homepage works, and a preview build cannot read live data or set production cookies.

## B01 • Secure the database and organization boundary

1. Expand the existing private schema using reviewed migrations. Preserve IDs, password provider links, encrypted sessions, roles, legacy work and fiscal history. Rehearse the upgrade on synthetic populated data.
2. Add tenant keys, composite references, restricted runtime roles, row-level policies, transaction-scoped tenant context and separate migration credentials. Test pooled connections across organizations.
3. Implement role grants, audit records, scoped idempotency, outbox delivery, job leases, quotas and an emergency switch for new jobs, payments and external writes.

**Pass when** one company cannot retrieve or change another company's records through a direct request, export, notification, search, stream or background task. A retry produces one durable effect.

## B02 • Complete real accounts and onboarding

1. Consolidate the two current login and signup implementations into the agreed shared pages. Preserve password manager support, password visibility, error messages and keyboard focus. Clear forms on mode changes.
2. Wire real signup to the existing /api/v1/auth/signup handler. Require email confirmation in Supabase. Use the {{ .Token }} variable in email templates. Configure a six-digit code and matching input validation. Use the provider’s configured expiry. Verify via /api/v1/auth/verify before creating an authenticated session.
3. Show the masked destination, code input, resend cooldown and change-email action. Never return the expected code in API responses, embed it in HTML, log it, store it in browser storage or expose it to analytics. Permit paste and autofill. Handle wrong, expired, reused and throttled codes without disclosing account existence.
4. Existing verified users sign in directly with password and any required MFA. Require a fresh code for recovery and use a separate purpose. Add Google through Supabase with PKCE, state validation, exact redirects and safe account linking. Provide session revocation, password change, MFA recovery, account export and deletion.
5. Ask one onboarding question per screen. Save progress, offer the tour or skip it, and resume interrupted setup. Owners create a company. Invitees use a unique six-digit company code plus an active invitation bound to the verified email. Preserve leading zeros. Support expiry, code rotation, removal, ownership transfer and organization switching. This code never verifies an email.

**Pass locally when** the mailbox simulator receives a code, no code appears on the real screen, invalid attempts fail and a returning member resumes the correct company. **Pass with providers when** two external email accounts and a Google account complete the workflows in staging, including recovery and revocation.

## B03 • Receive and map documents

1. Authorize the upload, enforce quotas, store the original privately, verify byte count and digest, then scan in quarantine. Add abandoned-upload cleanup and safe retry.
2. Parse CSV, XLSX and text PDF in a restricted process. Reject unsafe archives, formulas and unsupported files. Preserve sheet, row, cell, page and text references. Never infer missing facts.
3. Add field mapping, sample preview, unit selection, corrections and versioned mapping approval. Record exact numeric values and preserve SKU strings.

**Pass when** each supported format produces traceable values and a rejected or interrupted upload never reaches inference or billing.

## B04 • Turn expertise into approved rules

1. Use onboarding answers and authorized references to prepare questions. Implement scheduling, consent, adaptive follow-ups, pause, resume, completion and transcript export.
2. Support a real microphone, mute, interruption, reconnect, typed fallback, join and leave sounds. A local camera preview must be labeled accurately. Default raw audio retention to off.
3. Link every proposed fact to a transcript passage. Require expert corrections and confirmation. Compile a bounded rule definition, test supplied examples, compare versions, approve and activate. Keep previous versions for running jobs.

**Pass when** changing one approved rule changes the next job’s behavior, prior work stays reproducible and the model cannot directly approve a rule, access unrelated files or move money.

## B05 • Quote and reserve a job

1. Define versioned IDR pricing, eligibility, review deadlines and cancellation rules. Keep sample rates out of real accounts. Use an explicitly approved zero-fee pilot policy if testing without collection.
2. Show the maximum cost and obtain budget approval. Pin the file, map, rule, rate and terms. Atomically reserve available credit, create one job and enqueue work.
3. Implement hold release on cancellation, expiry, terminal failure and zero eligible records. Keep a free pilot path separate from paid settlement. Record a zero-fee entitlement with no fictional payment.

**Pass when** two concurrent submissions cannot overspend the same wallet and a lost response can be retried without creating another hold.

## B06 • Process, verify and route exceptions

1. Claim jobs using leases and checkpoints. Bound concurrency, time and model cost. Recover after a restart. Ignore stale worker results.
2. Run extraction through approved tools, verify source references independently, normalize units and prices with decimal arithmetic, flag conflicting claims and require review of possible duplicates.
3. Create assigned employee tasks for exceptions and physical stock checks. Support evidence, reassignment, due dates, escalation, reopening, notifications, read status and sound preferences. A person confirms physical counts.

**Pass when** an interrupted job resumes without duplicate effects. On the supplied six-row catalog with no reference matches, closing the missing-pitch exception unresolved leaves five eligible rows.

## B07 • Protect previews and deliver accepted results

1. Write protected results outside legacy workspace snapshots. Freeze the manifest, reconciled counts, evidence and fixed sample IDs. Show at most two eligible examples and always leave one hidden. Apply the same rule to equivalent reuploads.
2. Require a finance-authorized acceptance of the exact version and total. Atomically post the charge, release unused funds, issue entitlement and record invoice data. Preserve free access already granted to legacy work.
3. Generate CSV, XLSX and JSON from the accepted manifest. Recheck access at download. Implement disputes, correction versions and entitlement expiry or revocation where applicable.

**Pass when** no unpaid dataset leaks through the network, reports or exports. A test-only Rp2,500 rate on six reserved and five accepted records holds Rp15,000, charges Rp12,500 and releases Rp2,500 exactly once.

## B08 • Connect payments and finance

1. Implement hosted Midtrans checkout for funding, authenticated webhooks, independent server status checks and a durable event inbox. Browser redirects cannot grant funds.
2. Separate funding from result acceptance. Implement immutable journal entries, invoice numbering, receipts, adjustments, credit notes, approved refunds and daily reconciliation.
3. Cover pending, expired, duplicate, reversed and out-of-order events. Pause collection on unexplained differences. Require commercial approval before enabling live prices or issuing real invoices.

**Pass when** sandbox balances reconcile to provider events and internal postings after retries and refunds, with no second charge for the same records.

## B09 • Complete operations and verify the release

1. Finish analytics, support cases, staff permissions, retention, privacy requests, audit exports and incident tools. Calculate metrics from actual tenant events. Keep empty dashboards truthful.
2. Implement the ERP delivery contract with row acknowledgements and safe retries. Verify each named ERP separately before enabling it.
3. Run every registered and demo workflow on phone, tablet and desktop. Check light and dark themes, keyboard navigation, loading, denied access, disconnected devices, provider outages and quota exhaustion. Test all 39 acceptance cases from the build specification plus parity and deployment cases here.
4. Run a local release build and prepare the same checks for a temporary staging deployment in B10. Verify same-origin cookie handling, CSRF, proxy redirects, private response caching, uploads, microphone permissions and WebSocket reconnect. Restrict preview deployments to staging providers. Test load, provider limits, restore from backup and application rollback.
5. Package reproducible source, migrations, deployment configuration, test report, environment template and Windows Command Prompt setup instructions. Verify a fresh install from the archive.

**Pass when** every visible action has a tested result for each relevant role, and the team has demonstrated both recovery and rollback. List any external checks still pending for B10.

## B10 • Connect services, run a pilot and launch

Complete the code and local tests first. External checks in earlier stages can be run here once credentials exist. Keep each corresponding release gate open until the check passes.

1. Create separate staging and production environments. Configure HTTPS domains, API routing, database roles, private buckets, backups, alerts, timeouts and spend limits. Store each secret in the relevant server environment only.
2. Configure Supabase signup confirmation, recovery, Google callbacks, custom SMTP and sender-domain authentication. Test real delivery outside the project team. Keep public registration closed until reviewed policy documents and abuse controls are active.
3. Connect the approved language and speech services. Measure field precision, exception recall, unsupported claims, latency and cost against independent labeled supplier files. Stop activation if unsupported values are marked verified.
4. Verify sandbox funding, refunds and ERP acknowledgements. Have the operator approve pricing, tax handling, provider agreements, privacy terms, retention and the security review. Enable live money only with explicit approval.
5. Invite a small authorized pilot company with owner, expert, employee and finance roles. Run the complete workflow with permitted data. Record failures and reconcile every result. Resolve blockers and repeat.
6. Enable public signup gradually. Monitor verification failures, queue age, failed processing, storage, delivery and ledger discrepancies. Assign incident owners. Roll back the application and stop new risky actions on serious failure while preserving posted transactions and pending events.

**Release evidence** must identify the revision, database head, environment, executed checks, failures, skipped integrations, tested restore, owner and approval date. Local success, provider verification and production approval remain separate outcomes.

## Free-first operating plan

- Development can avoid paid API calls using existing hardware, local PostgreSQL, local mail capture and licensed local inference. Compute, internet and electricity still have costs.
- Supabase Free is a starting option for limited testing. Its published allowance includes 50,000 monthly active users, 500 MB database storage and 1 GB file storage. Inactivity can pause a free project. Set usage alerts and verify backup and recovery needs before relying on it.
- Use a dedicated SMTP provider for external recipients. Resend lists 3,000 monthly emails with a 100-per-day free cap. Budget for verification, resends and recovery, and verify the sender domain.
- Keep the frontend portable. Vercel Hobby is limited to personal, non-commercial use. Budget for Pro for commercial hosting or serve the frontend on the same approved host as FastAPI. The latter removes the separate Vercel bill, while server costs remain.
- Measure the actual cost per accepted record including compute, review, storage, retries, email and payment fees. Free-tier quotas are ceilings, not capacity guarantees.

## Provider references

- [Supabase pricing](https://supabase.com/pricing)
- [Supabase email codes](https://supabase.com/docs/guides/auth/auth-email-templates)
- [Supabase custom SMTP](https://supabase.com/docs/guides/auth/auth-smtp)
- [Resend pricing](https://resend.com/pricing)
- [Vercel plans and usage](https://vercel.com/pricing)
- [Vercel Pro](https://vercel.com/docs/plans/pro-plan)
- [Vercel function limits](https://vercel.com/docs/functions/limitations)
- [Midtrans pricing](https://midtrans.com/pricing)
