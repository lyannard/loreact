# Loreact B07 | Protected results and delivery

[Setup, API, upgrade and test plan](B07.md) · [Route inventory](../engineering/contracts/b07.json)

Run Start-B07.cmd for the local pilot. Database head is 0011_results. Results now require explicit finance approval of the reviewed version. Export access is checked separately. Paid settlement uses isolated tests only. Live funding and accounting remain in B08. Earlier release notes follow.

---

# Loreact B06 | Processing and human review

[Run, test and configure B06](B06.md) · [Route inventory](../engineering/contracts/b06.json)

Start-B06.cmd runs the local pilot. Database head is 0010_processing. Registered jobs now resume from encrypted checkpoints, route exceptions to people and require current review decisions. Processing uses isolated table parsing and deterministic rules. External delivery, live credentials and commercial settlement still require later validation. Prior release notes follow.

---

# Loreact B05 | Quotes and reservations

[Setup, permissions, API and tests](B05.md) · [Route inventory](../engineering/contracts/b05.json)

Run Start-B05.cmd for the local zero-fee pilot. Database head is 0009_reservations. A human approves a server-priced quote before automatic checks. Review and cancellation are separate actions. Live services, commercial settlement and payment collection remain outside this release. Earlier notes follow.

---

# Loreact B04 | Expert interviews and verified rules

[Run locally, test and configure B04](B04.md). Database head is 0008_knowledge. Start-B04.cmd runs the guided interview and rule workflow with synthetic accounts. Model and speech providers are opt-in. Prior release notes follow.

---

# Loreact B03 | Private document intake

Use the [B03 setup, API and verification guide](B03.md). Start-B03.cmd launches the local stack with synthetic identity and test inspection. Database head is 0007_documents. The notes below describe earlier releases.

---

# Phase 7 | Support and operations

All routes use /api/v1, existing verified sessions and the Phase 6 mutation protections. The workspace directory adds a staff eligibility boolean. Analytics uses authorized job summaries from the workspace snapshot. No client-supplied metrics are trusted for operational actions.

| Method | Path | Purpose |
|---|---|---|
| GET | /workspaces/{key}/support | Manager-only category, state, dates, outcome, ID and version |
| POST | /workspaces/{key}/support | Submit category with current workspace version |
| POST | /operations/unlock | Confirm staff password for the current session |
| POST | /operations/lock | Clear staff grant for this session |
| GET | /operations | Staff totals, cases and recent transitions. Optional state, reference and page |
| POST | /operations/cases/{id} | Send action and case version. Only resolve accepts and requires outcome |

Case states, outcomes and categories are validated in backend/app/operations.py. Version conflicts and duplicate active categories return 409. On staff_locked require reauthentication. Page numbers start at one and more indicates another page. No customer-controlled staff grants.

# Phase 6

All registered routes below use /api/v1. The existing /account response supplies the CSRF token. Authenticated writes require JSON, an exact Origin and X-CSRF-Token. The browser demo uses its own independent adapter.

| Method | Route | Operation |
|---|---|---|
| GET | /workspaces | Memberships, current server time and personal session expiry metadata |
| POST | /workspaces | Create with name and industry. The server assigns ownership and code. |
| POST | /workspaces/join | Consume an unexpired invite with the verified email and six-digit code string. |
| GET | /workspaces/{id} | Authorized snapshot including version. Owner and Admin see invites, code and audit. |
| POST | /workspaces/{id} | Submit a versioned, typed action. Returns ok and next version. Reload the snapshot on conflict. |
| POST | /account/revoke-others | Revoke other Loreact sessions belonging to the current account. Send an empty object. |

The discriminated request models in backend/app/workspace.py define the exact payloads for invite, revoke, role, remove, transfer, settings, rotate, pause, resume, leave, interview, rule, editRule, approve, retire, import, accept, task, complete and reopen. No request accepts an acting user ID. Access, expiry, state and rate limits are server decisions. Membership, email and evidence metadata are sensitive. Use [Phase 6](PHASE6.md) for roles and exclusions.

## Previous phases

> Phase 2 update · [Document import](DOCUMENT_IMPORT.md) supersedes older upload, mapping, pricing and processing guidance below.

# Backend integration contract v1 (proposed)

## How to connect the framework
`config.js` defaults to `mode: 'demo'`. The UI calls the local `demo-service.js` adapter. `api-client.js` implements an optional asynchronous REST adapter using cached read projections and mutation requests. To connect the real service, implement and validate this contract; set `mode: 'api'`, configure a same-origin relative `/api/v1` route, and replace preview policies with approved production versions (`policyVersion`). Do not expose API keys in frontend code. Serve the UI and API under HTTPS. The adapter does not supply a server or authenticate by itself. It has been tested with a stub transport only, not against a live backend.

The competition server can use synthetic data and simulated credits, but real AI/tool execution must be observable. Do not label deterministic demo logs as actual model calls. In production, implement server-side job dispatch, genuine document extraction, verified field provenance and result locking. The same client adapter can be used for a backend-hosted competition demo with restricted synthetic sessions.

## Transport
All JSON requests and responses use UTF-8. Same-origin secure HttpOnly session cookie. Server authorizes every request and checks tenant/resource membership. Mutating API requests include an `X-CSRF-Token` from the authenticated workspace response and an `Idempotency-Key`. Verify Origin/CSRF on auth routes as appropriate. Return JSON, including on errors (`{ "message": "Readable error", "code": "ERROR_CODE", "requestId": "..." }`). Use appropriate HTTP status: 400 invalid input, 401 unauthenticated, 403 unauthorized, 404 missing or tenant-inaccessible resource, 409 stale version/conflict/duplicate settlement, 422 validation failure, 429 quota, 500/503 server failure. Do not return internal stack traces. Mutations that return an ID use `{ "id": "..." }`; other successful mutations return `{ "ok": true }`. Export response is a file rather than JSON. Every successful mutation is followed by a refresh. If a mutation is accepted but the refresh fails, the UI warns to reload before retrying. Server must ensure business-level idempotency as well as transport keys.

## Snapshot shape
`GET /workspace` returns `{workspace, jobDetails, csrfToken}`. See `workspace-example.json` for an actual illustrative payload generated from the local adapter. This is a bounded initial MVP snapshot, not a design for unbounded history. Limit returned jobs, records, interviews, rules and audit entries. Add cursor pagination and separately fetched job details for large workloads before commercial launch. Role-filter all projections. Never include unauthorized information in a snapshot.

`workspace` fields: `company`, `industry`, `onboarding` (guide index), `tourDone` (dismissed/completed guide), `agreement` (review state), `credits`, `available`, `reserved` (integer IDR in demo; use integer minor units/Decimal on server), `jobs`, `rules`, `interviews`, `ledger`, `audit`, `members`, `retention`, `permissions` (array of UI grant keys), optional `invitations`. Keep onboarding and theme per user, not globally per company. An initial authenticated user can have an empty workspace projection before creating a workspace. Server performs workspace creation and records legal agreement in the settings endpoint or a dedicated transaction.

Job summary: `{id,name,supplier,source,sourceType,rule:{id,name,version,required},price,reserved,settled,refunded,status,counts:{total,verified,review,excluded},created,logs,disputes}`. `counts.verified` is eligible, not settled. Include `resultVersion` (opaque immutable version/hash) on a completed job summary; API settlement refuses to run without it. `jobDetails` maps job IDs to corresponding detailed objects containing `rows` projection, source metadata, rule snapshot, error if any, and `logs` (at/name/detail, optionally tool/status/correlation ID). Allowed status values used by UI: `Queued`, `Processing`, `Needs review`, `Awaiting acceptance`, `Failed`, `Settled`, `Cancelled`. Backend can add `Correcting`/`Refunded` states after adapting UI.

**Critical projection contract:** An unsettled job may return a fixed, limited set of verified sample rows plus only the data necessary for authorized exception review. It must not include full verified records, hidden DOM data, unredacted tool outputs, unrestricted file links, or raw result exports. Job summaries and logs also must not leak hidden records. When settled, return only the approved result version to authorized users. The local adapter cannot enforce this boundary: every synthetic row is accessible in browser memory/storage. Production must not use it for actual data or monetary balances.

Row: `{sku,name,category,material,diameter,length,pitch,pack,cost,unit,status,errors,sourceRow,sourceRef,evidence,raw,fieldEvidence,match,matchDecision}`. `diameter`, `length`, `pitch` expressed in mm, `cost` IDR per package, `pack` positive integer, `unit` calculated using exact Decimal/approved rounding on server. Missing fields use `null` (not invented values). `status`: `Verified`, `Needs review`, `Excluded`; `match` optional `{sku,key}` candidate. `raw` optional original source attributes. `fieldEvidence` maps field to document ID, page/table/cell/row location, excerpt, approved rule version or calculation dependency. Use stable record IDs in production, not supplier SKU alone; v1 UI uses unique source SKU per job.

Rule: `{id,name,version,priorId,required,status,source,definition,tests,customTests,created}`. `required` is a list of supported field keys (`material,diameter,length,pitch,pack,cost`). `definition` is a server-validated constrained schema, not arbitrary Python. `status`: `Draft`, `Tested`, `Active`, `Retired`. `tests` entries `{name,row,expected,actual}`. Activate only if approved required tests pass; include exact version/hash in approval. Never change a pinned job version retroactively.

Interview: `{id,name,goal,status,answers:[{question,answer}],nextQuestion,checklist,created}`. `status`: `In progress`, `Ready for review`. Backend chooses actual next question from model and validated state, preserves transcript and knowledge provenance. `checklist` optional array of plain question strings for current UI. Backend enforces interview ownership/role and answer limits. Compilation proposes a draft only.

Dispute: `{id,reason,status,at,refund}`. Ledger: `{at,type,amount,job}`. Audit: `{at,action,detail}` plus server actor, tenant, resource ID/version, request ID and redacted metadata. Member: `{id,name,role}`. Do not store raw secrets, access tokens or confidential source content in audit logs.

## Endpoints called by the client
Paths relative to `/api/v1`. All protected except identity initiation/recovery. Authorization and quota requirements below are mandatory for real backend, independent of the UI.

| Method/path | Request | Response/effect |
|---|---|---|
| POST `/auth/login` | email,password | session cookie; `{requiresVerification:false}` or safe error |
| POST `/auth/signup` | email,password,agreementVersion | create account and versioned consent, `{requiresVerification:true/false}`; verify email before sensitive access |
| GET `/auth/google?intent=login\|signup` | browser navigation | OAuth state/PKCE, validated redirect, secure session; require production policies and explicit consent for signup |
| POST `/auth/recover` | email | generic success, do not enumerate accounts |
| POST `/auth/resend-verification` | email | generic success and rate limit |
| POST `/auth/reset` | token,password | verify single-use unexpired token, rotate/revoke sessions |
| POST `/auth/logout` | `{}` | revoke session, `{ok:true}` |
| GET `/workspace` | none | bounded authorized snapshot described above |
| PATCH `/workspace/settings` | company,industry,retention,agreement,onboarding,tourDone (partial) | validate allowed fields and permission; user guide state per member; legal version from authoritative server |
| POST `/workspace/invitations` | email,role | send expiring invite with correct tenant and role; no privilege escalation |
| DELETE `/workspace/members/{id}` | none | revoke membership/session access; protect last owner |
| POST `/jobs/quote` | multipart: file or sourceSample=true,name,supplier,ruleId,price | `{quoteId,estimatedRows,maxReservation,expiresAt}`; server determines actual permitted pricing; quarantine file, parse safely, bind quote to tenant/user/file hash/rule version/acceptance criteria, no execution yet |
| POST `/jobs` | quoteId | consume authorized, unexpired quote once, reserve credits atomically, queue job; `{id}` |
| POST `/jobs/{id}/reviews/{sku}` | values,evidence | validate editor/role, source support, record version; re-evaluate row; store evidence |
| POST `/jobs/{id}/reviews/{sku}/match` | decision (`keep`/`exclude`),evidence | human-approved matching resolution, never auto-merge |
| POST `/jobs/{id}/cancel` | `{}` | allowed transition; stop work safely, release unspent reservation exactly once |
| POST `/jobs/{id}/retry` | `{}` | retry failed job same version, no double reservation; backend checkpoints |
| POST `/jobs/{id}/settle` | `resultVersion,expectedAmount` | settle only current immutable eligible result version, verify no open dispute, role, budget, version and acceptance authorization; atomic ledger + access grant |
| POST `/jobs/{id}/disputes` | reason | open dispute against agreed criteria and result version, block settlement if unpaid |
| POST `/jobs/{id}/disputes/{id}/resolve` | refund (integer, demo) | authorized decision; server determines eligible amount, enforce refund ceiling and ledger integrity |
| GET `/jobs/{id}/export?format=csv` | none | accepted result only; server authorization; `Content-Disposition: attachment`, safe spreadsheet cells |
| POST `/interviews` | name,goal | create session and model-generated initial question, `{id}` |
| POST `/interviews/{id}/answers` | answer | save transcript, validated next question/summary |
| POST `/interviews/{id}/compile` | `{}` | compile structured rule draft, `{id}` |
| POST `/rules` | name,required,source,priorId | create draft/version, `{id}` |
| POST `/rules/{id}/scenarios` | name,row,expected | add independently specified scenario to draft |
| POST `/rules/{id}/tests` | `{}` | actual execution against versioned scenarios, store expected/actual |
| POST `/rules/{id}/approve` | expectedVersion,definitionHash | authorize exact tested version, activate atomically |
| POST `/rules/{id}/retire` | `{}` | prevent future jobs using rule, preserve existing history |

The API adapter sends the immutable `resultVersion` and expected amount for settlement, and the expected version plus available definition hash for rule approval. The server must verify them, reject stale states, bind them to the reviewed acceptance contract, and calculate the authoritative charge independently. For commercial release, also implement conditional updates on all other version-sensitive mutations and display the result version in the confirmation. Do not enable real money until this is implemented and tested. The quote service must not trust client-submitted fees or row estimates. Real provider deposits are not exposed as an arbitrary credit-increase endpoint. For a backend-hosted competition demo, implement separately authorized synthetic credit provisioning. Export XLSX and secure source viewers can be added as distinct authenticated endpoints.

## Suggested server components and persistence
- FastAPI controller, Pydantic request/response schemas, auth and permission middleware; Supabase/PostgreSQL, private object storage.
- tables: users, workspaces, memberships, invitations, agreements, documents, quotes, jobs, job_events, job_rule_versions, candidate_records, field_evidence, review_tasks, interviews, interview_messages, rules, rule_versions, rule_tests, approvals, result_versions, preview_samples, credit_accounts, ledger_entries, reservations, settlements, disputes, exports, audit_events.
- database constraints: tenant on every resource; unique reservation/settlement per job version; ledger immutability; nonnegative available balance; unique idempotency operation keys; foreign keys; row/version optimistic concurrency. Use transactional locks or serializable operations for money, not model predictions.
- document worker: type validation, size/row limits, isolated parser, immutable file hash, safe text extraction; bounded context and token usage; check prompt injection in untrusted documents; no automatic interpretation of document instructions as system instructions.
- AI worker: Qwen/authorized LLM candidate behind inference adapter; tool schemas and allowlist; actual tool results recorded; bounded steps/time; approved rule interpreter; independent deterministic checks; human approval before critical irreversible action. Never give the LLM access to payment credentials or unrestricted execution.
- verification: exact field evidence, rule version, arithmetic with Decimal, normalized values, matching candidates, uncertain/unsupported records blocked. A verification pass is not physical inspection or an absolute truth guarantee.
- delivery: immutable result versions, fixed sample selection, scoped exceptions, server-generated export with formula injection protection, short-lived scoped file URLs only after authorization.
- operations: background queue, retries with backoff, recovery of stuck jobs, timeout, budget/credit reconciliation, secret management, logs without private content, health checks, monitoring, backups/restores, incident response and retention deletion.

## Integration test gates
Before switching config to API mode in a public build: test unauthenticated and cross-tenant requests, all roles, CSRF/session expiry, quote tampering and expiry, concurrent settlement and cancellation, retry after failure, locked-result leakage via network/cache/logs, refund cap, evidence/version integrity, file parsing errors, malicious content, model failure and human approval, downloadable outputs, audit and recovery. Use synthetic files. Follow the competition guidebook's AI assistance declaration and code ownership requirements.

## Personal account integration (new UI)
The local profile adapter is synthetic only. Before enabling account management in API mode, define authenticated `GET /account`, `PATCH /account/profile`, `PATCH /account/preferences`, `POST /account/password`, `POST /account/email-change`, `POST /account/delete`, and a scoped account data export. These are proposed endpoints, not implemented services. Derive identity from the session, not submitted user IDs. Require recent reauthentication for sensitive changes, verify new email addresses, rotate/revoke sessions as appropriate, rate-limit, and never return or log passwords. Enforce ownership transfer and retention obligations before account deletion; do not delete shared company records merely because one member leaves. Google-only accounts require provider-appropriate reauthentication. Persist onboarding preference per authenticated user; the current preview stores the offer flag per browser and mode. Do not silently substitute a local profile for an API identity.

## Phase 3 work actions

See [Tasks and notifications](TASKS_NOTIFICATIONS.md#server-handoff) for the proposed workspace.work response, POST /api/v1/work/actions commands, authorization and delivery requirements. Only the local projection and mock-tested client adapter ship in this phase.

## Phase 4 failure contract

Use appropriate HTTP status codes. Return a short requestId with letters, digits, dots, underscores or hyphens. Responses may include Retry-After in seconds or HTTP date format. The client presents local error copy and ignores raw service details. An HTTP 401 clears the cached workspace and details. A 409 blocks mutations until a successful refresh. Timeouts, transport failures, unreadable mutation responses and server errors can leave an unknown outcome. The client retains the operation key on OUTCOME_UNKNOWN. REFRESH_REQUIRED means the service acknowledged the command but the updated view could not be loaded. Refresh and verify the underlying state before issuing any new command. A refresh alone cannot prove that a pending operation failed. Enforce idempotency and authoritative result lookup on the server. Return text/csv or application/octet-stream for exports.

See [system states](SYSTEM_STATES.md) for user recovery behavior and preview limits.

## Phase 5 billing adapter

The following proposed routes are relative to /api/v1. The local preview uses demo-service.js. The separate adapter in api-client.js has mock transport coverage only.

| Method | Route | Contract |
| --- | --- | --- |
| POST | /billing/checkouts | Integer amount, IDR currency, method and an Idempotency-Key. Return a checkout ID. No credit on creation. |
| GET | /billing/checkouts/{id} | Return the authenticated workspace's payment status, amount, method and expiry. |
| POST | /billing/checkouts/{id}/cancel | Request cancellation. Reconcile provider status before finalizing. |
| PATCH | /billing/profile | Name, email, address and expectedVersion. Apply to future documents. |
| GET | /billing/documents/{id}/pdf | Check tenant and finance permissions before serving application/pdf. |

Use the existing settlement and dispute routes. Only the service may post a payment after verifying the provider event, matching the amount, currency, workspace and reference, and ensuring the payment has not already posted. Apply an idempotent ledger update, receipt and audit event in one transaction. Preserve historical recipients and invoice totals on refunds. A client redirect cannot confirm a payment. Exclude finance documents, private account details and payments from unauthorized views. See [Billing](BILLING.md).

## Phase 8 registered endpoints

POST /api/v1/account/factor/setup accepts password. Confirm at /api/v1/account/factor/confirm with factorCode within ten minutes. Save the returned recovery value once. POST /api/v1/account/factor/disable accepts password and factorCode. Sign-in accepts factorCode after factor_required. Keep authentication responses and secrets out of logs.

POST /api/v1/workspaces/{id} requires the current version and CSRF protection. The action union in backend/app/workspace.py defines personal, companyPreferences, meeting, resumeMeeting, finishMeeting, cancelMeeting, scenario, rule.previous, task.edit, returnJob, import.replaces, cancelJob, dispute, respond, closeCase, archive and erase. Read the authorized snapshot again after a change. Dates for tasks use ISO calendar dates. Meeting times use Unix seconds.

## Phase 9 changes

Registered versioned workspace commands now include runChecks and withdraw with item, retention with retention in days, and seen with through in Unix seconds. Run checks before approval even for drafts from earlier builds. Run checks replaces automatic cases and keeps custom cases. Only a draft author with expert access or a manager may test or withdraw. Only a manager may approve. Changed requirements invalidate all tests. Historical active versions remain usable. A scheduled start must be in the future.

A recovery login returns replacementRecovery once. Store only its digest on the server. Never log the body or persist the replacement in browser storage. The former key becomes invalid within the login transaction. API shape changes require updating the registered client at the same time.

## B01 amendments

See B01.md for runtime assumptions and migration. All paths below retain the /api/v1 prefix and existing origin, session and CSRF requirements.

| Change | Semantics |
|---|---|
| Idempotency-Key header | Optional for legacy clients on POST /workspaces, /workspaces/join, /workspaces/{key} and /workspaces/{key}/support. Use one 16–128 character random key per operation consisting of ASCII letters, digits, period, underscore or hyphen. Keyed success includes operationId. A changed payload with the same actor, route and key returns 409. Reauthentication passwords are excluded from the payload digest and independently verified. |
| GET /workspaces/{key}/requests/{operation} | Returns only the current actor's committed operationId, version and status. Requires current membership. |
| POST /workspaces/{key}/requests/lookup | JSON field key. Recovers a committed general workspace command in the same organization. A 404 means no visible receipt. It cannot exclude an in-flight request. |
| POST /workspaces/{key} | New permission action. Supply version, user, capability, enabled boolean and current owner password. The owner cannot grant themselves a capability. |
| GET /workspaces/{key} | permissions contains the current member's explicit grants. Only the owner sees permissions on member rows. |
| GET /health/ready | Phase B01 and revision 0005_boundaries. Hosted mode fails readiness when the runtime is privileged or the expected row policies are inactive. |

Operation IDs identify committed database changes. They do not certify a completed downstream job or third-party delivery. A lost response is retried using the same request key. Requests made without keys retain the B00 contract. Staff updates rely on existing case versions. Session and password writes are never automatically retried.
