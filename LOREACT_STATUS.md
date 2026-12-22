# Loreact B07 | Protected results and delivery

[Setup, API, upgrade and test plan](docs/B07.md) · [Route inventory](engineering/contracts/b07.json)

Run Start-B07.cmd for the local pilot. Database head is 0011_results. Results now require explicit finance approval of the reviewed version. Export access is checked separately. Paid settlement uses isolated tests only. Live funding and accounting remain in B08. Earlier release notes follow.

---

# Loreact B06 | Processing and human review

[Run, test and configure B06](docs/B06.md) · [Route inventory](engineering/contracts/b06.json)

Start-B06.cmd runs the local pilot. Database head is 0010_processing. Registered jobs now resume from encrypted checkpoints, route exceptions to people and require current review decisions. Processing uses isolated table parsing and deterministic rules. External delivery, live credentials and commercial settlement still require later validation. Prior release notes follow.

---

# Loreact B05 | Quotes and reservations

[Setup, permissions, API and tests](docs/B05.md) · [Route inventory](engineering/contracts/b05.json)

Run Start-B05.cmd for the local zero-fee pilot. Database head is 0009_reservations. A human approves a server-priced quote before automatic checks. Review and cancellation are separate actions. Live services, commercial settlement and payment collection remain outside this release. Earlier notes follow.

---

# Loreact B04 | Expert interviews and rule approvals

[Guide](docs/B04.md) · [Verification](engineering/BUILD_STATUS.md) · [Current API](engineering/contracts/b04.json)

The registered workflow supports consent, turn-based dictation, guided or provider-assisted follow-ups, transcript review, cited rules, independent examples and version-pinned document evaluations. B04 includes provider adapters. Live quality, production proxy behavior and physical devices still need acceptance. No commercial jobs or payments are enabled. B05 adds quoting and reservations. Earlier release decisions below are historical.

---

# Loreact B03 | Private documents

[Setup and rollout](docs/B03.md) · [Tests](engineering/BUILD_STATUS.md) · [Current API](engineering/contracts/b03.json)

Registered users can upload and resume private files, review traceable values, correct column choices and approve a specific version. The worker inspects supported CSV, XLSX and selectable-text PDF tables. Export storage is private. Paid jobs and result delivery remain disabled. B04 covers expert interviews and rule verification.

Hosted acceptance remains open. Validate Supabase, the private scanner, the proxy, backup recovery and retention controls before using confidential data. Earlier release decisions below are historical.

---

# Loreact B02 | Release update

22 December 2026 · [B02 runbook](docs/B02.md) · [Verification results](engineering/BUILD_STATUS.md) · [Current API](engineering/contracts/b02.json)

The B01 snapshot below remains historical. B02 adds registered email verification with a masked destination, Google PKCE and one-time reauthentication, account email changes, deletion cancellation, resumable per-member setup, invitation renewal and optional SMTP delivery. It preserves demo isolation and historical work. Migration 0006_identity_flows adds a private table for expiring sign-in transactions. Reapply runtime grants.

**Current decision.** The B02 code passed local API and database checks. Both [GitHub checks](https://github.com/lyannard/loreact/actions/runs/50952527736) passed, including Docker and Chromium. Hosted integration acceptance remains open. Continue engineering with B03 private document ingestion. Do not enable public signup, confidential files or paid delivery on the basis of local evidence.

---

# Loreact B01 | What works and what remains before launch

**21 December 2026 · [B01 source snapshot](https://github.com/lyannard/loreact/commit/ee18afc2c1ed405d2aa16b9add317a1bf29b2506) · Database revision `0005_boundaries` · Next phase [B02](#b02)**

**Decision — keep public registration, confidential uploads and real payments closed.** B01 is ready for local development with fictional data. A registered user can verify an account against a local inbox, create a company, invite an expert, capture knowledge manually and review work. The system cannot yet take an actual supplier document through automated verification, collect an approved fee and deliver a protected result.

The first production release should turn one digital supplier catalog into evidence-backed component records for a manufacturing team. Start with non-safety-critical fasteners, one CSV, XLSX or selectable-text PDF and up to 200 candidates per commercial job. A person resolves uncertainty and confirms physical stock. Scanned PDFs, machinery control, engineering certification and unrestricted autonomous actions are outside this release.

## How to read this repository

- **Current behavior** comes from the [registered client](frontend_phase1/), [FastAPI application](backend/app/), [migrations](backend/migrations/versions/), [tests](backend/tests/) and [B01 contract inventory](engineering/contracts/b01.json). The inventory counts 31 API and health handlers and 39 workspace commands. The 54 earlier route proposals are design inputs. Some capabilities use a single command route. Counting unmatched paths would give a misleading completion percentage.
- **Earlier phases** describe successive UI releases and baseline work. The sample dashboard, earlier status pages, proposed OpenAPI and SQL design seed do not establish what a registered user can do. Use [B01 setup](docs/B01.md) for this revision and [the build specification](engineering/Loreact_Backend_Build_Spec.md) for target behavior. Use Alembic for schema changes.
- **Evidence standard** — “implemented” below means code exists in the B01 snapshot. Local tests, live integrations and operational approval have separate gates. Check the [test record](#evidence) before making a deployment decision.

## What is finished in B01

| Area | Implemented and usable within the stated boundary | Remaining boundary |
|---|---|---|
| Homepage and demo | Original [homepage](index.html), responsive assets, public pages, demo account flows and an interactive [sample workspace](dashboard.html). Browser simulations cover meetings, jobs, tasks, notifications, billing, exports and reports. | Sample data, codes, model responses, balances and documents prove UI behavior only. Never send these effects to a customer account. |
| Registered app | Separate login, signup, verification, recovery, dashboard and workspace entry pages. [Shared auth control](auth-mode.js) switches modes. [Registered UI](frontend_phase1/secure.js) and [flows](frontend_phase1/flows.js) call the API. | The page implementations still diverge. Complete shared components, resumable setup and cross-device parity in B02–B09. |
| Identity | [Supabase adapter](backend/app/provider.py) for password signup, verification, resend, login, user lookup, recovery, password change and logout. Local identity service and test inbox let a developer run the flow without credentials. | Hosted confirmation, real email deliverability, Google, account linking and full recovery testing remain open. |
| Account security | [Session and account API](backend/app/main.py), encrypted provider credentials in server sessions, origin and CSRF checks, rate limits, security headers, authenticator setup and recovery, session revocation, profile, consent, export and deletion requests. | A deletion request does not establish erasure across providers, files and backups. Verify session expiry, step-up and production proxy behavior. |
| Companies | [Workspace service](backend/app/workspace.py) handles creation, membership directory, invitations, verified address plus six-digit company code, code rotation, roles, removal, ownership transfer, preferences, audit and stale edits. | Test the complete hosted invitation lifecycle and apply membership checks to every new resource. A company code alone grants no access. |
| Expert knowledge | Scheduling, typed answers, meeting state, draft rules, editing, scenario checks, approval, withdrawal and retirement. Owners can reauthenticate to delegate rule approval to an Expert and revoke it. Existing manual Owner and Admin approval stays available. | Checks on supplied fields cannot establish production rule correctness. Adaptive dialogue, speech, evidence capture and a versioned execution engine remain open. |
| Documents and review | Browser import, mapping and submission of manual rows. Server work items support review, acceptance, return, disputes and archival. The legacy import schema allows up to 250 rows. | Mapped data can appear in a workspace snapshot. This path cannot protect unpaid results. B03–B07 need separate private records and the new 200-candidate limit. |
| People and notifications | Assigned tasks, state changes, activity visibility, seen markers, preferences and client sound cues exist. | Finish durable event delivery, escalation, offline recovery and verified links to the actual exception or meeting. |
| Results and money | Manual acceptance and legacy export paths. [Demo billing](billing.js) simulates the payment experience. | No commercial wallet, verified funding, protected entitlement, production invoice, refund or ERP delivery. Manual acceptance moves no funds. |
| Reporting and support | Workspace summaries and [operations API](backend/app/operations.py) for categorized support cases, versions, transitions, staff allowlist, temporary unlock and lock. | Reports need reconciled production sources. Staff access needs production controls, monitoring and incident procedures. |
| Deployment | [Static builder](scripts/build.py) generates separate allowlisted `dist/app` and `dist/demo` packages with Vercel configuration. [Compose](compose.yaml), [container build](backend/Dockerfile), health checks and [CI definition](.github/workflows/b01.yml) are included. | A static export needs a configured API. GitHub upload does not deploy a running application, worker, database or provider. |

### What changed at the database boundary

B00 supplied the reproducible development setup and four earlier schema revisions. [Migration 0005](backend/migrations/versions/0005_boundaries.py) adds seven tables, tenant indexes and defaults without converting existing manual work into paid records.

1. **Isolation.** PostgreSQL policies cover 14 scoped tables. A verified server session determines the actor. The API checks membership, binds transaction-local company context and rechecks membership under lock for writes. Account data stays server-only. SQLite exercises application checks only.
2. **Privileges.** [Provisioning](backend/app/provision.py) separates API, worker and reporting groups. Only the trusted services set database scope. An owner connection can bypass normal policies. Keep it in the migration process. Existing budget, finance and export grant storage does not authorize live financial effects.
3. **Retries.** [Request claims and receipts](backend/app/boundaries.py) cover keyed create, join, workspace command and support submissions. The registered client reuses a key after a dropped response. Receipt lookup is scoped. Keep legacy compatibility and require keys for new costly writes.
4. **Background work.** Audited workspace changes write an event in the same transaction. [Dispatch](backend/app/dispatch.py) provides leases, retry handling, stale-worker protection and consumer receipts. The [relay](backend/app/relay.py) advances a reporting watermark. It does not parse documents or send customer messages.
5. **Limits.** Defaults are 500 manual work items, 2,000,000 stored characters for new manual entries and 100 MiB in object reservations. A reservation records metadata. It supplies neither private storage nor malware scanning. Check both deployment and company switches before every future sensitive effect.

<a id="evidence"></a>
## What has actually been tested

| Evidence | Outcome | Limits |
|---|---|---|
| Import to GitHub | All 219 tracked files matched the B01 ZIP. The Git tree for the source commit is `dba578be79f3ec379db24305e5c4fd41c7d34230`. The release scan passed. | This handoff is a separate addition after the import. A release scan is only one security check. |
| Import-time offline rerun | `python scripts/check.py` passed with Python 3.12 and Node 24. 39 Python tests passed, four PostgreSQL-specific tests skipped, one deprecation warning. Eleven Node suites, syntax and contract checks, local HTTP account flow and both static builds passed. | Identity was simulated locally. Some JavaScript tests exercise synthetic services or mocked HTTP. Track the Starlette/AnyIO warning on the next dependency update. |
| [Recorded B01 verification](engineering/BUILD_STATUS.md) | PostgreSQL 16.2 run recorded 43 passing tests, including restricted roles, pooled scope, concurrent retries, competing workers and migration interruption. Local restore compared nine populated tables. | This is earlier release evidence. The PostgreSQL and SQLite suites overlap. Do not add their totals. |
| Open environment checks | Reproduce Windows launch, Docker stack and browser flows. Check the actual [GitHub Actions logs](https://github.com/lyannard/loreact/actions) for the revision. Verify hosted PostgreSQL, Vercel routing, Supabase, external mailbox, models and payment provider. | A workflow file or a green local test is insufficient evidence of an external integration. |

### Reproduce locally

From a clean checkout with Python 3.12 and Node 22 or 24, run in Windows Command Prompt. Use an isolated development directory with no hosted database variables.

```bat
py -3.12 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -r backend\requirements-test.txt
python scripts\scan.py
python scripts\check.py
Start-B01.cmd
```

1. Confirm `0005_boundaries` at [readiness](http://localhost:8000/health/ready). Create a fictional account on the [registered page](http://localhost:8000/signup.html). Read the code from the [local test inbox](http://127.0.0.1:8025/). The inbox must remain local.
2. Create a company, invite an Expert and use another browser profile to verify the invited address and join. Test a wrong code and an unrelated verified address. Delegate approval, pass rule checks, revoke the permission and confirm further approval is denied.
3. Open the [sample site](http://127.0.0.1:8827/). Verify separate data and sessions. Keep these hostnames exactly as shown. Stop the launcher with Ctrl+C.
4. Follow the [database runbook](docs/B01.md) for a **disposable local** PostgreSQL 16 test instance and the optional container smoke tests. Never point the test suite at a shared system. Back up a previous installation and its keys before migrating. Native SQLite and Docker volumes are separate.

## Production completion plan

Work in [roadmap](engineering/ROADMAP.md) order. Implement and test adapters locally first. Keep a second, open checkpoint for real service verification if credentials will be connected in B10. Use fictional fixtures in development. An unavailable dependency must return a clear unavailable state. Never fall back to sample records in a real account.

### B00 and B01 follow-up — close environment gaps

- [ ] Run both CI jobs on a clean checkout, including container startup, non-development image checks and real Chromium flows. Confirm the Windows instructions on a clean machine. Record skipped tests and fix any failures before relying on CI.
- [ ] Rehearse an empty install and a populated B00 upgrade. Leave `0005_boundaries` and [its frozen table definitions](backend/app/schema_b01.py) unchanged. Use a new migration for each future schema change. Compare row identities, approvals, membership, access grants and account state before and after restore.
- [ ] Prove separate non-owner API, worker and reporter logins, no row-security bypass, clean pooled connections, denied cross-company reads and writes, revoked access and stale-worker rejection on the chosen database. Keep owner credentials out of all running services.

**Exit test.** Restore into a second database, provision roles again, replay a dropped request once and compare effects. Verify no sample site can read registered data.

<a id="b02"></a>
### B02 — complete real accounts, invitations and onboarding

- [ ] Keep login and signup on the same design and mode switch with distinct submission logic. Clear sensitive fields on switch. Preserve password managers, keyboard focus, password visibility, autofill and actionable errors. Hide local inbox shortcuts, sample credentials and synthetic labels in the real build.
- [ ] Route signup through `POST /api/v1/auth/signup`. Require Supabase email confirmation and use `{{ .Token }}` in the email template. Match the configured six-digit length and expiry. Show a masked address, pasteable input, change-address action, resend cooldown and retry guidance. Exchange the submitted code via `POST /api/v1/auth/verify`. Never expose the expected code in a response, screen, browser store, log or analytics event. The local simulator is development-only.
- [ ] Complete Google through Supabase using PKCE, validated state, exact redirects and safe account linking. Handle OAuth-only step-up, fresh authentication for sensitive actions, expired sessions, rotation, logout across devices, email changes, purpose-specific recovery, MFA loss and account deletion status. Limit abusive attempts without disclosing who has an account.
- [ ] Resume onboarding on first verified login. Ask one question per step about industry, company size, position and responsibilities. Save progress per user, allow corrections and end with tour or skip. Separate creating a company from joining one. Bind an unexpired invitation to a verified email and a six-digit company code stored as a string. Preserve leading zeros. Test resend, expiry, rotation, removal, switching and the last-owner constraint.

**Exit test.** Two external inboxes and one Google sign-in complete signup, return login and recovery in staging. Reject replayed, expired and wrong-purpose codes. A removed member loses access even from an already open tab. See [B02 handoff](engineering/NEXT.md).

### B03 — receive, inspect and map documents

- [x] Add private quarantine, approved-source and export storage. Authorize size and quota before upload. Bind a short-lived upload grant to one company and object. Verify digest, length and actual format server-side. Scan in isolation, clean abandoned parts and release reservations. Keep raw documents out of logs and public URLs.
- [x] Implement restricted CSV, XLSX and text-PDF parsing with CPU, memory, decompression, page and row limits. Handle encoding, quoted fields, duplicate headers and blank cells. Reject unsafe formulas, encrypted files, unsupported scans and over-limit jobs with actionable reasons. Keep SKU strings, decimal precision, source page, sheet, row, cell and excerpt.
- [x] Build progress, cancel, retry, column mapping, unit selection, sample inspection, error correction and explicit approval in the registered app. Save a versioned mapping and link every derived value to its source. Missing data remains unknown.

**Exit test.** Equivalent supported files produce matching values with source locations. A 201-row file fails the commercial limit. A rejected, abandoned or unauthorized upload cannot start model processing or incur a charge. See [document design](engineering/09_DOCUMENTS.md).

### B04 — interview experts and activate verified rules

- [x] Use approved profile context to avoid repeating onboarding. Confirm scope and consent, offer scheduling and authorized references, then ask adaptive questions about decisions, exceptions and examples. Provide device checks, join and leave sounds, microphone controls, interruption, reconnect, pause, resume, typed fallback and transcript review or download. Label any local camera preview. Default raw audio retention to off.
- [ ] Verify configured live speech recognition, dialogue and speech synthesis behind replaceable adapters. Bound calls, latency and cost. Keep documents and transcripts as untrusted input. Restrict model tools by user, tenant, job and action. Prohibit arbitrary code, direct approvals, transfers and payments.
- [x] Link proposed facts to transcript passages and source evidence. Require expert corrections and explicit confirmation. Compile a constrained [rule definition](engineering/contracts/rule.schema.json), validate types and dependencies, run independently authored positive, negative and boundary tests, show differences and require authorized approval. Pin immutable versions for in-flight work. Support supersession and rollback.

**Exit test.** Vary an answer and observe a genuine follow-up. Change one approved rule and verify a changed result on a new job while the earlier job reproduces its original result. An unapproved draft cannot influence a job.

### B05 — quote a job and reserve the maximum cost

- [x] Define server-owned IDR pricing, eligibility, exclusions, quote expiry, cancellation, review deadlines and terms. Distinguish budget approval from final finance acceptance. Display candidate count, rate, ceiling and release conditions before confirmation. Require explicit zero-fee pilot terms if no money is collected.
- [x] Pin customer, source digest, mapping, rule, rate and terms to a quote. In one transaction recheck permissions, feature switches and available funds, reserve the maximum, create one job and enqueue it. Use integer IDR postings, exact decimal calculations, locked balances, unique business identifiers and replayable receipts.
- [x] Handle insufficient credit, expired quotes, cancellation, timeout, terminal failure and zero eligible results. Define the retry window and release unused holds exactly once. Show available and reserved amounts separately. Sandbox balances stay in test environments.

**Exit test.** Race two submissions against one remaining balance. Reject overspending and stale quotes. Losing the HTTP response and retrying yields one job and one reservation. Confirm release after cancellation. See [ledger vectors](engineering/fixtures/ledger-vectors.json).

### B06 — process jobs and resolve exceptions

- [x] Connect [worker processing](engineering/10_JOB_WORKER.md) to dispatch, a scheduler and an isolated parser or inference service. Pin inputs, heartbeat leases, checkpoint each stage and reject stale writes. Bound concurrent tenants, tool calls, execution time and retries. Handle cancellation during inference and replay failed work without duplicate effects.
- [x] Extract through [permitted tools](engineering/contracts/tool_registry.json). Validate outputs against schemas and independently check evidence, units, package size, price basis, material, dimensions and identity. Calculate unit costs deterministically. Flag conflicting sources, possible duplicates and insufficient evidence. Preserve stable record IDs independent of SKU.
- [x] Show real progress, safe activity summaries and recovery actions. Create employee tasks with evidence, assignee, due time, escalation, reassignment, reopening and resolution. Route physical counts to people and compare their recorded evidence with an authorized digital stock source. Never infer a physical count from a file.
- [x] Deliver deduplicated in-app and configured email alerts with read state, preferences, accessible visual cues and optional sound. Recheck access when opening a notification. A corrected row must revalidate affected matches and invalidate any stale unpaid result version.

**Exit test.** Interrupt a worker mid-job, resume on another process and check one result per candidate. Trigger a provider outage, a conflicting field and a duplicate. Confirm correct routing and no invented values, repeated alerts or stuck holds.

### B07 — protect results, settle acceptance and deliver files

- [x] Separate new protected outputs from existing manual snapshots. Grandfather legacy access without retrospective billing. Freeze evidence, counts, rule and mapping versions, eligibility, price and a result digest after review. Require total candidates to equal eligible plus unresolved plus excluded.
- [x] Return only counts, necessary exception evidence and a fixed sample. For `n` eligible records show at most `min(2, max(0, n - 1))`. A single eligible record has no full preview. Do not rotate samples on sorting, filtering, retry, correction or equivalent reupload. Apply the same restrictions to search, analytics, caches, logs, downloads and support.
- [x] Show the exact manifest version and total. Block stale or disputed acceptance. Recheck finance permission. Atomically post one charge, release the balance of the hold, grant access and record invoice inputs. Issue a separately labeled zero-fee entitlement for an approved free pilot. Provide rejection, evidence-based dispute, independent resolution, versioned correction and post-delivery remedy paths.
- [x] Generate safe CSV, XLSX and JSON exports from the accepted version only. Prevent spreadsheet formula execution. Authorize each download, use expiring grants, audit delivery and retry export failures without charging again. Enforce revocation and retention.

**Exit test.** Inspect every pre-acceptance response as each role. No hidden rows are delivered to the browser. Double submission, a failed export and a later retry must leave one settlement and one valid entitlement. See [results and ledger contract](engineering/11_RESULTS_BILLING.md).

### B08 — integrate real funding and accounting

- [ ] Connect the approved payment gateway, initially Midtrans sandbox for IDR. Create checkout orders server-side. Authenticate callbacks, verify status independently and match merchant, order, currency and amount. Persist an event inbox and deduplicate replays. Never credit a browser redirect.
- [ ] Separate a wallet top-up from acceptance of a specific job. Handle pending, expired, failed, late, reversed and out-of-order events. Provide authorized finance screens for payment status, transaction history, receipts, numbered invoices, adjustments, credit notes and approved refunds. Preserve original journal entries and link corrections.
- [ ] Reconcile provider records, deposits, fees, holds, settlements, invoices, refunds and balances daily. Alert on differences, suspend affected collection and give staff a reviewed resolution path. Approve the treatment of prepaid credits and taxes before enabling live funding.

**Exit test.** Reorder and replay sandbox events, interrupt checkout and repeat a partial refund. Trace each posting back to its source and demonstrate a balanced ledger with no duplicate credits or over-refunds.

### B09 — finish operations, delivery and release verification

- [ ] **Reporting and administration.** Compute tenant metrics from real events with explicit timezones, denominators, filters, freshness and empty states. Reconcile totals with manifests and ledger entries. Add paginated history and bounded detail endpoints. Finish support ownership, escalation, audit export, narrow staff permissions, MFA, expiring access and reviewed emergency actions.
- [ ] **Delivery.** Implement the ERP contract for each supported destination with field mapping, destination credentials, per-row acknowledgements, retry keys, partial failures and a reconciliation view. Disable any unverified connector. Keep file export available under the same entitlement checks.
- [ ] **Privacy.** Enforce retention schedules for originals, audio, transcripts, model traces, results, exports, backups and logs. Complete access, data export and deletion requests across identity and storage providers. Handle ownership transfer, required accounting retention, legal holds and reapplication of deletions after recovery.
- [ ] **Frontend parity.** Walk every feature in the [role and workflow matrix](engineering/PRODUCTION_MATRIX.md) in both modes. Preserve the visual style. Share components, keep origins, cookies, storage and adapters separate and never expose fake financial data to registered users. Check links from homepage to the intended account mode and back. Disable unavailable effects with a clear explanation.
- [ ] **Accessibility and resilience.** Test phone, tablet and desktop in supported browsers, light and dark mode, narrow widths, zoom, focus order, screen readers, keyboard, touch and reduced motion against WCAG 2.2 AA. Cover empty, loading, success, denied, offline, stale, throttled, maintenance, quota and expired-session states. Check long filenames, large tables, modal focus and recovery after refresh.
- [ ] **Operations.** Add structured redacted logs, request and job correlation, metrics, traces, alerts, readiness probes, capacity limits, dependency and secret scanning, reviewed migrations, release approvals and rollback drills. Monitor authentication, oldest queued event, dead letters, inference failures, storage, delivery and money mismatches. Set measured service and recovery targets with an accountable responder.
- [ ] **Validation.** Run all 39 acceptance cases in the [build specification](engineering/Loreact_Backend_Build_Spec.md), [security and model checks](engineering/12_TEST_ACCEPTANCE.md), browser and API regression, load and recovery tests. Complete independent security review and retest fixes. Benchmark at least 100 independently labeled rows before pilot. Report precision by field, exception recall, coverage, unsupported claims, latency and cost with denominators.

**Exit test.** Produce a reproducible release candidate with no unresolved launch blockers, no unsupported verified values on the safety set, reconciled reports, successful restore and redacted evidence for every required role and failure path.

### B10 — connect providers and release gradually

These steps require environment access and operator decisions. Use distinct staging and production projects. Start with local PostgreSQL, local mail capture, synthetic fixtures and licensed local inference where feasible. Check current commercial terms, capacity, backups and costs before choosing any free tier.

| Order | Configure and verify | Required proof |
|---|---|---|
| 1. Infrastructure | HTTPS domains, restricted networking, private PostgreSQL, separate migration and runtime credentials, encrypted private buckets, secret store, rotation, backups, alert routes and spending limits. | Restore in isolation, confirm tenant policies on the managed database and test denied file access. |
| 2. Application | Serve the registered and demo builds on separate origins. Deploy FastAPI, supervised workers, scheduler and isolated inference. Route the app API through a tested same-origin proxy or serve the registered client from FastAPI. Never publish the repository root as a static website. | Test HTTPS cookies, exact origins, CSRF, proxy headers, timeouts, API health and logout. No local identity service, mailbox or privileged keys in a public bundle. |
| 3. Identity and mail | Configure Supabase confirmation and recovery templates, expiry, Google callbacks, custom SMTP, sender authentication, quotas and bounce handling. | Verify external inbox delivery and all B02 denial and recovery cases using non-team addresses with permission. |
| 4. Models and data | Approve model and voice licenses, data processing terms, retention, regions, access and compute budgets. Pin versions. | Reproduce the B04 and B06 benchmarks on target hardware with actual tools and provider calls. |
| 5. Commercial operations | Connect sandbox checkout and approved ERP test endpoints. Review [commercial gates](engineering/15_COMMERCIAL_GATES.md) and [launch checklist](LEGAL-LAUNCH-CHECKLIST.md) with the responsible operator, counsel and finance lead. | Approve terms, privacy, applicable Indonesian obligations, data agreements, support, incident notification, pricing, tax, merchant eligibility and refund rules. No real money before explicit sign-off. |
| 6. Pilot and rollout | Invite one authorized company. Assign owner, expert, employee and separate finance authority. Use permitted data, record human review time and measure cost per accepted record. Start with a zero-fee pilot or explicitly approved controlled transactions. | Reconcile every outcome, resolve blockers and rerun. Only then expand registration and paid access in stages with monitored limits. |

**Exit test.** Repeat the complete journey below on the deployed release candidate and verify the approved production configuration with controlled smoke tests. Keep public enrollment or sensitive operations closed wherever an integration or approval is outstanding.

## End-to-end release rehearsal

Use the [six-row catalog](engineering/fixtures/sample-catalog.csv) with no prior matches and a **test-only** rate of Rp2,500 per eligible accepted record. These are expected outcomes for the future system. They are neither B01 results nor a customer price.

1. A verified owner creates company A. A second verified owner creates company B. Invite an expert and employee into A, explicitly grant approval and finance authority to the appropriate people and confirm B cannot see A's activity. Verify the demo stays isolated.
2. Interview the expert, confirm the pitch requirement and approve an independently tested fastener rule. Save the transcript reference and version. Verify the same job pins that version even if a newer one is approved.
3. Upload the catalog to A, inspect its evidence and approve mapping. Fund through the sandbox, authorize six candidates and hold **Rp15,000**. Retry the submission. Verify one reservation and one job.
4. Stop and restart a worker. Route `BLT-003` to a human because pitch is missing. Close it unresolved without supplying a value. Keep `BLT-006` distinct from `BLT-001` because the steel grades differ. Confirm **six total, five eligible, one unresolved and zero excluded**.
5. Verify at most two fixed samples across refreshes and equivalent uploads. Attempt acceptance with a stale version and as an employee without finance rights. Neither may move funds. An authorized reviewer accepts the exact manifest once. Charge **Rp12,500** and release the unused **Rp2,500**. The release returns unspent funds and does not create a refund.
6. Interrupt export creation and retry. Confirm CSV, XLSX and JSON each contain the same five entitled records. Check destination acknowledgements, invoice totals and audit history. Remove access, then verify stale links and old tabs fail.
7. In a separate scenario, dispute before acceptance and block settlement. Correct the result and require approval of the new version. Test an authorized post-payment partial refund twice, verify a single adjustment and credit note and reconcile the sandbox statement. Repeat a cancellation with no charge.
8. Recover a backup in isolation and replay outstanding events. Check memberships, deletion markers, manifest digests, entitlement history and ledger balances. No duplicate posting, notification or external write may occur.

## Release checklist and ownership

Assign one accountable person to each row. The IDs below cover both [acceptance tables](engineering/Loreact_Backend_Build_Spec.md#acceptance-suite-from-the-source-package). They remain open for the deployed commercial release even where B01 provides partial test coverage.

| First checkpoint | Responsible function | Evidence IDs |
|---|---|---|
| B01 foundation | Database and security | MIG-01, SEC-01, SEC-02, SEC-03 |
| B02 identity | Identity and frontend | AUTH-01, AUTH-02, MFA-01, ORG-01 |
| B03 intake | Data engineering | DOC-01, DOC-02 |
| B04 knowledge | Model engineering and domain expert | AI-01, AI-02, AI-03, RULE-01, RULE-02, RULE-03, VOICE-01 |
| B05–B06 execution | Backend and workflow QA | JOB-01, JOB-02, REVIEW-01, TASK-01, NOTIFY-01 |
| B07 delivery | Security and settlement | SEC-04, BILL-01, BILL-02, BILL-03, EXPORT-01, DATA-01 |
| B08 money | Finance and payments | PAY-01, TAX-01 |
| B09 operations | Product, operations and privacy | UX-01, UX-02, UI-03, OPS-01, OPS-02, METRIC-01, PRIV-01, ERP-01 |
| B10 rollout | Release owner | RELEASE-01 and a repeat of the complete journey |

For each gate record the commit, database revision, environment, configuration version, test ID, expected and actual result, redacted evidence link, open issue, owner and sign-off date. Keep customer documents, tokens, credentials, private logs and provider secrets out of this public repository.

**Stop conditions.** If tenant data leaks, a verified field lacks evidence, access survives revocation, balances disagree or a restore loses effects, pause the affected operations immediately. Disable new jobs, model calls, payments or external writes at both company and deployment levels as appropriate. Preserve the audit trail, pending events and posted entries. Drain workers, reconcile in-flight work, restore to a separate database if necessary and roll traffic back to a compatible application and schema. Never repair a posted ledger by deleting history. Reopen only after the responsible owner verifies the fix and repeats the failed gates.

**Next change.** Start B02 from the imported snapshot. Preserve the original homepage, historical records and demo isolation. Update the contract inventory, tests, release evidence and this tracker as each checkpoint closes.
