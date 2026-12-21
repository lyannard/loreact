# Loreact backend implementation specification

**Entry point for coding agents.** Use this file with the actual Loreact Phase 9 repository. It defines what to build and how to prove it. It is not a claim that the proposed systems already exist.

- Input archive SHA-256 `ec20748ad9be91461a70d340f95b7196c286145e041bc19c904acc168924b7fa`
- Baseline release is Phase 9, database head `0004_workflows`. Root means the extracted `Loreact/` directory. Python 3.12 and Command Prompt examples are intentional.
- First read the implementation contract and inventory below. Chapters 01–30 are detailed implementation instructions. Chapters 31–34 are operator actions after local success. Chapters 35–39 are reference procedures. Use all chapters, including the testing and release appendices.
- Deliver working code, migrations, complete client integration, reproducible local tests, deployment automation, evidence and a human operator guide. Do not stop after producing a plan. The user authorizes local implementation, not real transactions or public deployment.
- Keep the original customer scope. This system converts expert knowledge into evidence-supported supplier catalog decisions for manufacturing procurement. One paid result is one eligible record in the exact accepted version. No fee for excluded, unresolved or duplicate-excluded records. Initial service prices are fixtures only.

## Implementation contract for the coding agent

### Required working method

1. Locate the root by AGENTS.md, backend/app/main.py and frontend_phase1/workspace.html. Work in a clean version-controlled branch. Do not initialize a replacement app, rewrite unrelated work or run deployment commands on a customer system. Record the base commit and ZIP digest. If supplied code differs, report the exact drift and reconcile it before modifying interfaces.
2. Read AGENTS.md, engineering/START_HERE.md, engineering/prompts/BUILD_AGENT.md, the 16 engineering chapters, contracts, fixtures, docs/PHASE6.md through PHASE9.md and docs/API_CONTRACT.md. Compare these with the registered routes and clients. Preserve the current code as migration truth. Treat proposed SQL, credentials, legacy adapters and architecture examples as design inputs. Resolve the differences listed below in short decision records. Follow repository constraints and explicit operator decisions.
3. Create engineering/PRODUCTION_MATRIX.md with a row per feature, action, actor, route, persistence effect, denial, recovery, audit event, test, evidence and status. Maintain engineering/BUILD_STATUS.md and engineering/NEXT.md with the last green commit, changed files, migration, commands, output, known failures, pending external work and next step. Track built, locally verified, provider verified and approved separately. Never advance status based on screenshots or generated test descriptions.
4. Implement executable code in increments. For every slice add failing tests first, then migration, domain logic, authorization, transport, registered UI, integration tests, operator documentation and evidence. Run affected tests after every slice. On failure reproduce, identify the cause, fix and rerun. Keep moving on independent work if credentials are unavailable. Do not end a phase with implementations replaced by TODO, fixture, pass, hardcoded success, silent fallback or disabled tests.
5. Produce runnable adapters before requesting provider setup. Place deterministic providers under tests or an explicit isolated local runtime. Enforce an exclusion check on production images. Build real request serialization, validation, error translation, timeouts, redaction and sandbox tests with explicit opt-in. Never use live credentials in CI by default. Do not buy, publish, message customers, accept terms, alter live DNS or enable production writes without specific authorization.

### Delivery sequence and merge gates

| Slice | Implement together | Must demonstrate before moving the dependent path |
|---|---|---|
| B00 | Inventory, baseline, generated route diff, configuration validator, Compose, lock files and CI | Reproducible Phase 9 tests and clean local startup without external accounts |
| B01 | Schema expansion, tenant repositories, audit, idempotency, outbox, lease engine, roles and flags | Two-tenant PostgreSQL suite, upgrade rehearsal, stable retry and pooled-session isolation |
| B02 | Identity, email, OAuth, MFA, consent, onboarding, invites, staff restrictions and privacy cases | Local mailbox lifecycle, organization switch, grant revocation, expired callback and transfer tests |
| B03 | Private objects, quarantine, parser isolation, evidence, file review, mapping and quotas | Three supported formats, exact references and failure cleanup |
| B04 | Text interview, consent, streaming speech, transcript, compiler and deterministic rule engine | Adaptive contract, interruptions, stale approval and changed-behavior checks |
| B05 | Pricing, wallets, holds and job submission bound to a frozen contract | Competing orders cannot spend the same available credits |
| B06 | Model tools, worker execution, evidence verification, duplicate review, employee tasks and notifications | Kill and reclaim an attempt with no duplicate results or lost assignments |
| B07 | Immutable results, fixed preview, settlement, entitlements, delivery and correction | No unreleased rows, atomic settlement under concurrency and byte-checked export |
| B08 | Hosted checkout, event inbox, refunds, invoices, credit notes and reconciliation | Signed sandbox replay contract, timeout recovery, duplicate and out-of-order events |
| B09 | ERP receiver, reporting, support, retention, monitoring, browser coverage, release automation | Full local acceptance, incident and isolated restore rehearsal, no dead registered actions |
| B10 | Operator setup, provider verification, pilot and sign-off | Live evidence per configured provider and explicit human approval before customer use |

Implement common object, queue and outbox abstractions in B01. In B02–B09 supply a runnable local verification path for each integration. Live provider verification is a separate B10 gate. If the context window ends, save a handoff containing exact tests and continuation instructions. Do not reset progress. Parallel contributors may own different modules if authorized, with one integration owner for shared contracts and migration ordering.

### Architectural choices and conflicts to resolve

- Keep backend/app/main.py:create_app as the entry point. The current module exports a factory. Use the --factory flag. Keep the existing type and route names while extracting services. Do not shadow app/schemas.py or app/provider.py with similarly named packages. Put public DTOs in app/contracts/, trusted logic in app/domain/, tenant queries in app/repositories/, external clients in app/providers/, jobs in app/worker/ and route registration in app/api/.
- Existing code hardcodes 0004_workflows, and /health/ready still includes a historical phase number. Coordinate the revision guard with every additive migration and report the real build and supported schema range. Keep /health/* at root. Expose prefixed aliases only if a verified client requires them. The older proposed spec has a different prefix.
- The legacy static API adapter is not a switch for the registered backend. Keep the standalone demo independent. Never attach credentials, actual jobs or real billing to it. Do not import root demo-service.js, demo-operations.js, identity.js or studio.js on registered routes. Share pure UI, field labels and formatters after checking assumptions. Retain the current registered homepage routes, registered profile and role navigation.
- The registered workspace snapshot currently exposes all permitted job rows. Do not store new protected paid records in work_items.data. Add separate rows and explicit safe projections. Stop building protected exports in delivery.js from unpaid snapshots. Legacy action accept cannot mint entitlement for the new pipeline. Migrate original access as grandfathered manual access only. Block cross-mode IDs. Separate flows in the UI when terms differ.
- Browser parsing is limited to 200 rows while Phase 9 import accepts 250 via API. Preserve the legacy path for existing records. Apply 200 candidates to new jobs everywhere. Legacy workspaces have a 500-item limit. Replace global scanning with indexed pagination and per-tenant capacity checks. Always allow edits, withdrawal, cancellation and retention even when creation quota is reached.
- The current phase has a 256 KiB workspace JSON cap, a 16 KiB ordinary API cap, strict JSON and Origin requirements, and a camera/microphone denial header. Stage bounded route exceptions for streaming, voice and callbacks. Do not loosen the whole site. Preserve provider-signed event authentication, user CSRF, trusted origins, request correlation and no-store.
- Phase 9 current roles are Owner/Admin/Expert/Employee. Finance is an explicit permission set. Staff is a separate domain. For a real tenant assign high-impact grants through explicit setup, step-up and audit. Do not infer privileges from duties or migrate test permissions by default.
- In Phase 9 account signup, verification and reset are distinct operations. Existing parameter names in app/schemas.py override older agreementVersion examples. Google is an addition. A provider user does not imply a Loreact session. Require MFA after all external callbacks. Existing factor setup and operator unlock require password, so add provider-based reauthentication for OAuth-only accounts.
- The old proposal's /operations/{key} would overlap staff routing. Use /workspaces/{org}/requests/{operationId} and a scoped idempotency lookup. Full account deletion is currently a request, never mark it completed on request creation. A direct client-selected refund amount is demo-only.
- Separate manual task completion, evidence validation, result acceptance, gateway payment and delivery. A gateway top-up funds the wallet once. Acceptance consumes a hold once. Do not also create a direct per-result checkout for the same charge.

### Target resource contract

Prefix W = /api/v1/workspaces/{org}. Other global routes below are relative to /api/v1 unless explicitly marked. These are additions or coordinated replacements. Use stable IDs. Do not register duplicate method/path combinations. Preserve working legacy clients with temporary adapters to the same service functions, or perform a versioned cutover and document old-client behavior. Give /join and other fixed routes priority over dynamic paths. Generate OpenAPI from actual models. For each endpoint declare typed input, allowed stage, projection, rate cap, version, idempotency, pagination, errors, audit event and tests for allowed and denied actors.

| Domain | Proposed resource actions | Essential invariant |
|---|---|---|
| Account | POST /auth/google/start, GET /auth/callback, POST /auth/factor/complete, POST /account/reauth, PATCH /account/preferences, POST /account/email-change, POST /account/email-change/confirm | Consume short-lived intent once. Never expose provider tokens in a client redirect. |
| Sessions and privacy | GET /account/sessions, DELETE /account/sessions/{id}, POST /account/data-requests, GET /account/deletion/{id}, GET /account/data-requests/{id}/file | Verify step-up and ownership. Revoke session immediately. Expire downloads. |
| Membership | GET W/bootstrap, PATCH W/onboarding, POST W/invitations/{id}/resend, PATCH W/members/{id}/grants, POST W/closure, GET W/audit | Consume existing workspace commands through the same grant checks. No last-owner orphan. |
| Work status | GET W/requests/{operationId}, POST W/requests/lookup, GET W/events?after=, GET W/search | Actor, route and workspace-bound. No key or content in query logs. |
| Interview | GET or POST W/interviews, GET W/interviews/{id}, POST suffixes /join-ticket, /turns, /pause, /resume, /finish, /cancel, /summary, /confirm, /compile, GET /transcript | Versioned answers, confirmed facts and consent. WSS W/interviews/{id}/audio uses authenticated first frame. |
| Rules | GET or POST W/rules, GET W/rules/{id}, POST suffixes /versions, /scenarios, /tests, /approve, /withdraw, /retire, GET /versions, /diff, /export | Require immutable version, input hash, scenario hash and passing interpreter run. |
| Upload | POST W/documents, PUT W/documents/{id}/content, GET W/documents/{id}, POST suffixes /complete, /mappings, GET /fragments/{fragmentId}, DELETE W/documents/{id} | Bound bytes, never accept arbitrary remote URL. Respect hold and retention. |
| Budget | GET W/pricing, POST W/quotes, GET W/quotes/{id}, POST W/quotes/{id}/authorize | Signed-in budget authority and frozen contract. |
| Execution | GET or POST W/jobs, GET W/jobs/{id}, GET suffixes /events and /reviews, POST suffixes /cancel, /retry, /abandon | One job per quote. Retry same pinned inputs. |
| Review | POST W/jobs/{id}/reviews/{reviewId}, POST suffixes /match, /close, POST W/jobs/{id}/corrections | Recheck evidence and issue version, never accept free-form status. |
| Results | GET W/jobs/{id}/results/preview, POST W/jobs/{id}/settle, GET W/results, GET W/results/{id}, POST W/results/{id}/exports, GET W/exports/{id}, GET W/exports/{id}/content | Use explicit entitlements for every format, including search. |
| Tasks | GET or POST W/tasks, PATCH W/tasks/{id}, POST suffixes /complete, /reopen, /reassign, /observations | Typed link to source issue and role constraints. |
| Alerts | GET W/notifications, POST W/notifications/read, PATCH W/notification-preferences, POST or DELETE W/push-subscriptions/{id} | Scope receipts to member, device and visible event. |
| Billing | GET W/billing/{wallet,ledger,orders,invoices,receipts,credit-notes}, PATCH W/billing/profile, POST W/billing/orders, GET W/billing/orders/{id}, GET W/billing/documents/{id}/file | Braces listing alternatives mean distinct fixed paths. Finance reads only. |
| Provider | POST /webhooks/midtrans, GET /billing/return | Signed event and server status establish payment. Return page is informational. |
| Cases | POST W/jobs/{id}/disputes, GET W/disputes/{id}, POST suffixes /evidence and /acknowledge, POST /operations/disputes/{id}/decision, POST /operations/refunds/{id}/execute | Separate customer, adjudicator and fiscal executor. No caller-created credit. |
| Integration | GET W/connectors, POST W/connectors, POST W/connectors/{id}/test, POST W/results/{id}/deliveries, GET W/deliveries/{id}, POST W/deliveries/{id}/retry | Dry run, destination approval and idempotent row acknowledgements. |
| Reporting and lifecycle | GET W/analytics, GET W/analytics/export, PATCH W/retention, POST W/results/{id}/archive, POST W/results/{id}/erase, GET /operations/health | Server aggregation and scoped exports. Purge requires authorization and hold checks. |

### State transitions and command ownership

Each row describes a backend-owned transition. Reject unknown transitions. Return the committed state, new version and request ID on a successful mutation. On a stale command return a scoped conflict, refresh the resource and request a new confirmation. Keep state history append-only. Implement a test per edge and one forbidden reverse edge for each state machine.

| Aggregate | Progression | Guard and recovery |
|---|---|---|
| Interview | scheduled → active ↔ paused → summary → confirmed → compiled | Consent precedes the first media frame. Confirmation pins the transcript. Amendments create another summary and revoke pending compilation. Cancellation stops capture and scheduled tasks. |
| Rule | draft → tested → approved → active → retired | A change forks a draft. Failed tests block promotion. Activation atomically retires the previous pointer. Keep running jobs pinned. |
| Document | initiated → receiving → quarantined → scanning → parsing → ready | PUT saves immutable bytes. POST /complete seals the exact generation and queues inspection once. Rejection or expiry cannot be retried under a changed file digest. |
| Quote | offered → authorized → consumed | /authorize records a delegated approval only. A directly empowered submitter can approve in POST /jobs. Only that job transaction reserves money. Expired and superseded quotes require replacement. |
| Job | queued → processing → needs_review → awaiting_acceptance → settled | Skip review when no open issues remain. Resume verification after a decision. A job with no eligible records closes and releases its hold. A lost approval race returns conflict and the new safe version. |
| Hold | reserved → captured_and_released or fully_released | Retryable failure preserves a finite hold. Cancellation, abandonment or expiry releases the remaining amount once. Serialize expiry with settlement. Never capture a released hold. |
| Funding | created → pending → confirmed or failed or expired | Only verified provider status permits credit. Resolve ambiguous status by lookup. Record later reversals as new fiscal events. Freeze affected spending on an uncovered reversal. |
| Task | open → assigned → in_progress → resolved or closed_unresolved | Reassignment increments the version. An authorized reopen creates a new review if prior results are frozen. Task completion by itself grants no billing rights. |
| Dispute | open → investigating → decided → remedy_pending → closed | Permit dismissal without a remedy after recording grounds. Link remedies to the original immutable settlement. Close the fiscal path only after reconciliation. |
| Delivery | requested → generating → ready → expired or revoked | Regeneration uses the same accepted manifest. Reauthorize at download. Record connector acknowledgements separately from file generation. |

Use an explicit transition policy for cancellations, failures and manual recovery across these aggregates. Do not equate a technical failure with a customer cancellation. Write membership checks, resource locks, transition, event and replay reference in the same transaction. Notify after commit. For account-global commands, session and identity checks replace the organization constraint. Document each exception.

### Database specification

Use a private PostgreSQL schema. Keep the current schema name and migration history. Every tenant table below includes org, stable ID, creation time, and version where mutable. Explicit primary key (org,id), or equivalent unique constraint for every composite parent reference. Use timestamptz for new instants, date for local deadlines, bigint for bounded integer IDR, NUMERIC for exact technical amounts, text for SKU and constrained JSONB for validated immutable payloads. Validate IDs, enums, ranges and status transitions at the server. Foreign keys to fiscal records use restrict, never destructive cascades. Add indexes for all claim paths, composite foreign keys, tenant filters and stable cursor orders.

| Group | Proposed tables and required payload | Constraint or operation |
|---|---|---|
| Security | oauth_intents(state_digest, browser_digest, encrypted_verifier, expires, consumed), stepups(subject, session, action, object_digest, expires, used), access_grants(member, capability, scope), policy_receipts(subject, version, content_digest, accepted_at) | Unique intent digest and subject/policy revision. Atomic consume. |
| Lifecycle | privacy_requests, purge_targets, deletion_tombstones, legal_holds, legacy_map(kind, old_id, source_digest, target_id), data_access_events | Replay-safe deletion per target, preserve fiscal minimum. |
| Reliability | request_keys(actor, route, key, payload_digest, operation, status, result_ref), outbox(event_key, payload_ref, available_at, attempts, sent_at), consumer_receipts(consumer,event), operations | Unique scoped request and consumer event. Never replay a raw secret response. |
| Interviews | interviews(assignee, goal, starts_at, state), participant_consents, messages(sequence, role, content_ref, client_turn_id), fact_sources, summary_versions, confirmations, media_sessions | Unique per interview sequence and client turn. Derived facts reference messages in that interview. |
| Knowledge | rule_families, rule_versions(family, revision, definition, digest, predecessor), scenario_sets, scenarios, test_runs(interpreter, definition_digest, scenario_digest), approvals, activations | Unique family/revision. One active pointer. Approvals pin tested hashes. |
| Source | documents(object_key, object_generation, digest, size, state, expires), scans, parse_runs, fragments(document, locator, raw_ref, digest), maps(sheet, fields, digest), assertions | Unique immutable storage key. File names never become paths. |
| Processing | quotes(actor, source, mapping, rule_version, criteria, amount, expires), jobs(quote, state, cancel_requested, fence), work_queue, tenant_slots, checkpoints, tool_events, model_usage | Unique job per quote. Unique checkpoint by candidate, stage and input digest. |
| Records | record_versions(job, candidate, revision, state), field_evidence, identity_candidates, review_issues, decisions, approval_manifests, manifest_rows, preview_budgets, preview_ids | Stable canonical budget. Manifest rows immutable with record-version references. |
| Finance | price_versions, wallets, holds, journal_transactions, journal_lines, funding_orders, gateway_inbox, settlements, entitlements, fiscal_documents, disputes, approved_remedies, cash_refunds, reconciliation_runs | Separate posting procedure. Unique provider transaction, initial charge per job and business key per reversal. |
| Delivery | artifacts(entitlement, format, schema_version, digest, state), downloads, connectors, delivery_attempts, row_receipts | Unique logical artifact and receiver row key. Store only secret references. |
| Work and operations | tasks, observations, notifications, user_receipts, channel_attempts, reminders, metric_events, daily_rollups, incident_events | Unique active issue task and event/recipient/channel. Extend support_cases and support_events without exposing tenant data. |

For a shared database role, set tenant context locally inside a transaction after explicit membership authorization. Fail closed if absent. Implement scoped identity discovery separately for listing a user's memberships. Never rely on request headers as trusted tenant context. Do not grant the connection role BYPASSRLS. Test row policies with the real restricted roles. Review all exceptions for cross-tenant staff summaries and background work. Reject orphaned decision, payment, document, transcript and attachment references.

### Exact domain examples and race handling

Use the following as behavioral specifications. Implement them as real tests and services in Python, not literal pseudo-implementations.

```text
authorize(request, grant, resource)
  resolve provider-verified subject and active opaque session
  require current policy, active membership, matching org and explicit grant
  load scoped resource, reject inaccessible object without disclosing details
  validate allowed transition, step-up and expected resource version
  repeat sensitive checks while holding locks before writes

reserve(quote, idempotencyKey)
  begin transaction and acquire unique scoped request claim
  lock in documented common order, re-read budget and active quote
  verify actor, file, map, rule, rate, contract, expiry and row ceiling
  require available >= maximum and no prior job for this quote
  post available -maximum, reserved +maximum
  create job, hold, queue, audit, outbox and replay result together
  commit before returning the new ID

settle(job, manifest, idempotencyKey)
  authenticate and reauthorize even on replay
  begin transaction, acquire request claim, lock tenant wallet then job and hold
  compare stored frozen version, acceptance digest, amount and contract
  reject stale, cancelled, disputed, unauthorized, non-final or already consumed input
  charge = integer_rate * count(eligible immutable record versions)
  require 0 < charge <= remaining original hold and one settlement per job
  post reserved -hold, available +(hold-charge), earned +charge
  insert acceptance, settlement, entitlement, invoice source, outbox and audit
  commit once, render files afterward
  on uniqueness conflict roll back and return authorized prior outcome or 409

worker.commit(checkpoint)
  update only when tenant, job, lease token, current fence, unexpired lease,
    permitted state and cancel_requested=false all match
  if affected rows != 1 discard late result
  persist validated output and outbox with checkpoint atomically
```

Record a global lock order covering request key, tenant grant or budget, wallet, quote, job, hold, manifest, case and fiscal document. Acquire only needed locks, ordered by ID within a class. Test every competing path with independent PostgreSQL connections and a synchronization barrier. A failed operation must never leave a durable debit without entitlement. A payment return page, browser event or worker retry cannot authorize settlement.

**Example request bodies** use placeholder IDs. Replace them with typed IDs in OpenAPI. A client sees digest references, never authoritative writeable totals.

```json
{
  "mapping": {"sheet":"Supply","fields":{"sku":"Code","material":"Grade","pitch":"Pitch mm"},"units":{"pitch":"mm"},"expectedVersion":2},
  "quote": {"documentId":"doc","mappingId":"map","ruleVersionId":"rule","criteriaId":"contract"},
  "review": {"expectedVersion":4,"decision":"supply_evidence","field":"pitch","value":"1.25","unit":"mm","fragmentId":"fragment","reason":"Confirmed in supplement"},
  "settle": {"resultVersion":3,"manifestDigest":"digest","eligibleDigest":"digest","criteriaDigest":"digest","expectedAmountIdr":12500,"currency":"IDR","acceptAllEligible":true,"stepUpId":"proof"},
  "export": {"format":"xlsx","schemaVersion":1,"resultVersion":3}
}
```

The example mapping is partial for illustration. Require all configured columns before quoting. A supplemental fragment must come from an authorized, scanned, linked source. Otherwise reject it. A technical assertion is never silently upgraded into source evidence.

### Provider and configuration contract

The current backend/app/config.py reads APP_ENV, PUBLIC_BASE_URL, DATABASE_URL, SUPABASE_URL, SUPABASE_PUBLIC_KEY, SESSION_ENCRYPTION_KEY, CSRF_SECRET, REGISTRATION_ENABLED, POLICY_VERSION, TERMS_FILE, PRIVACY_FILE, SESSION_SECONDS and STAFF_USER_IDS. Keep their validation on upgrade. Use APP_ENV=production for both staging and production security controls. Require an explicit DEPLOYMENT_TIER in those environments. Allow provider sandboxes only in staging or isolated development, and real money only in production with separate approval. Neither staging nor production may run synthetic identity or local fixture adapters.

The following names are proposed settings to implement, document and validate. Provide .env.example with no usable secrets. Validate unknown Loreact-owned settings rather than rejecting unrelated platform variables. Include config examples for localhost, staging, production and a rotation procedure. All privileged values must use a vault or a read-only secret mount. Give the web service no blanket ability to enumerate private files.

| Area | Proposed settings and required behavior |
|---|---|
| Release | DEPLOYMENT_TIER, BUILD_SHA, DEMO_ENABLED, ALLOW_SYNTHETIC_PROVIDERS, NEW_JOBS_ENABLED, LIVE_PAYMENTS_ENABLED, EXTERNAL_WRITES_ENABLED. Deny invalid combinations. Defaults disable side effects. |
| Data | MIGRATION_DATABASE_URL, DB_POOL_SIZE, DB_POOL_TIMEOUT, OBJECT_STORE, STORAGE_ENDPOINT, STORAGE_SECRET_REF, QUARANTINE_BUCKET, SOURCE_BUCKET, EXPORT_BUCKET, SCANNER_URL, MAX_EXPANDED_BYTES. No public ACL. |
| Identity | OAUTH_CALLBACK_URL, GOOGLE_ENABLED, ENCRYPTION_KEY_ID, PREVIOUS_KEYS_REF, STEP_UP_TTL_SECONDS, SESSION_IDLE_SECONDS. Google client credentials live in the approved provider configuration. |
| Language | MODEL_PROVIDER, MODEL_BASE_URL, MODEL_ID, MODEL_KEY_REF, MODEL_TIMEOUT_SECONDS, MAX_MODEL_CALLS, MAX_JOB_TOKENS, TENANT_DAILY_COST_LIMIT, MODEL_REGION. Fail closed when required cost or scope metadata is missing. |
| Speech | VOICE_ENABLED, STT_ENDPOINT, STT_MODEL_ID, TTS_ENDPOINT, TTS_VOICE, SPEECH_KEY_REF, AUDIO_MAX_SECONDS, RAW_AUDIO_RETENTION. No retention by default. |
| Queue | LEASE_SECONDS, HEARTBEAT_SECONDS, MAX_JOB_ATTEMPTS, RETRY_HOLD_HOURS, TENANT_JOB_LIMIT, JOB_DEADLINE_SECONDS. Tune against measured load. |
| Billing | PAYMENT_MODE, MIDTRANS_SERVER_KEY_REF, MIDTRANS_MERCHANT_ID, PAYMENT_WEBHOOK_URL, PAYMENT_RETURN_URL, APPROVED_PRICE_VERSION, INVOICE_ISSUER_REF. Use provider-defined sandbox and production endpoints, never arbitrary callback values from the customer. |
| Messages | SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD_REF, MAIL_FROM, PUSH_ENABLED, VAPID_PRIVATE_KEY_REF, VAPID_PUBLIC_KEY. Separate auth mail from app mail. |
| ERP | ERP_ENABLED, ERP_ALLOWED_HOSTS, CONNECTOR_SECRET_REF, ERP_REQUEST_TIMEOUT. Destination and authorization per tenant. Prevent redirects out of approved hosts and access to private control-plane addresses. |
| Operations | ERROR_REPORTING_DSN_REF, OTEL_EXPORTER_OTLP_ENDPOINT, LOG_LEVEL, RETENTION_POLICY_VERSION, BACKUP_TARGET_REF, ALERT_DESTINATION_REF. Never record request bodies by default. |

**Provider specifics**

- Supabase email uses verified identity returned through the configured project. Configure confirmation and reset mail templates to include `{{ .Token }}`. Use documented code verification types for the chosen flow. Confirm providers and SMTP using test accounts. For Google, configure the Supabase provider callback at Google and the application callback at Supabase. Never pass an unverified email to an account lookup as proof of ownership.
- For a server-hosted model, implement an actual llama.cpp-compatible client against a tested build. Pin chat template, context, tool format and version. Validate the returned structured payload even if the vendor claims schema enforcement. Measure real latency before increasing worker concurrency. Provide adapter-specific setup for a chosen alternate hosted model only if selected. No integration can rely on personal ChatGPT or Claude web sessions.
- For speech, implement compatible streaming adapters or isolated local services. Confirm real model files and licensing for speech engines and voices. Support headphones, echo control, barge-in, typed fallback, recognition corrections and explicit consent. Device selection and a moving waveform alone do not meet the voice requirement. Optional remote video is separately scoped and must never be implied by a local preview.
- Use Midtrans Snap hosted redirects for the proposed payment integration. Consult the current official environment-specific API reference. Keep the original notification strings. Verify the documented SHA-512 signature over the concatenated order_id, status_code, gross_amount and provider signing secret, in that exact order, using a constant-time comparison. Compare amounts separately via Decimal. Fetch trusted status server-to-server with the correct merchant environment. A returned redirect never funds an order. Deduplicate transport notifications and successful business effects separately. Sandbox contract tests must include declined, pending, expired, wrong amount, final success, delayed status, duplicate, refund and chargeback. Never store payment credentials in fixtures.
- Define a real versioned HTTPS receiver protocol. POST an immutable delivery ID, schema version, ordered row IDs and digest with a scoped credential and idempotency header. Define status lookup and partial row outcomes. Implement a reference receiver and tests. Do not claim compatibility with arbitrary ERP products. Require the customer’s approved API, sandbox, field mapping and permissions before enabling a named ERP. No purchase orders or inventory writes in the initial scope.

## Source-derived inventory and route reconciliation

These are the actual Python route declarations under /api and /health in the Phase 9 ZIP. Inspect the handlers for response semantics. A declaration does not certify external integration.

| Method | Current route | Source under backend/app |
|---|---|---|
| GET | `/api/v1/account` | `main.py → account` |
| POST | `/api/v1/account/consent` | `main.py → consent` |
| POST | `/api/v1/account/delete` | `main.py → request_deletion` |
| GET | `/api/v1/account/export` | `main.py → export_profile` |
| POST | `/api/v1/account/factor/{action}` | `factors.py → factor` |
| POST | `/api/v1/account/password` | `main.py → password` |
| PATCH | `/api/v1/account/profile` | `main.py → update_profile` |
| POST | `/api/v1/account/revoke-others` | `workspace.py → revoke` |
| GET | `/api/v1/auth/csrf` | `main.py → preauth` |
| POST | `/api/v1/auth/login` | `main.py → login` |
| POST | `/api/v1/auth/logout` | `main.py → logout` |
| POST | `/api/v1/auth/recover` | `main.py → recover` |
| POST | `/api/v1/auth/resend-verification` | `main.py → resend` |
| POST | `/api/v1/auth/reset` | `main.py → reset` |
| POST | `/api/v1/auth/signup` | `main.py → signup` |
| POST | `/api/v1/auth/verify` | `main.py → verify` |
| GET | `/api/v1/operations` | `operations.py → console` |
| POST | `/api/v1/operations/cases/{ticket_id}` | `operations.py → transition` |
| POST | `/api/v1/operations/lock` | `operations.py → lock` |
| POST | `/api/v1/operations/unlock` | `operations.py → unlock` |
| GET | `/api/v1/workspaces` | `workspace.py → index` |
| POST | `/api/v1/workspaces` | `workspace.py → create` |
| POST | `/api/v1/workspaces/join` | `workspace.py → join` |
| GET | `/api/v1/workspaces/{key}` | `workspace.py → detail` |
| POST | `/api/v1/workspaces/{key}` | `workspace.py → command` |
| GET | `/api/v1/workspaces/{key}/support` | `operations.py → requests` |
| POST | `/api/v1/workspaces/{key}/support` | `operations.py → submit` |
| GET | `/health/live` | `main.py → liveness` |
| GET | `/health/ready` | `main.py → readiness` |

## Current workspace actions

POST /api/v1/workspaces/{key} with action and version plus the class-specific fields below. Consult the indicated Pydantic class in workspace.py for types, optionality, caps and defaults. Preserve these behaviors for existing manual records while migrating new workflows. Extend existing actions only when semantics stay compatible.

| Action | Model | Fields besides action and version |
|---|---|---|
| `invite` | Invite | email, role |
| `revoke` | Cancel | email |
| `role` | RoleChange | user, role |
| `remove` | Remove | user |
| `transfer` | Transfer | user, password |
| `settings` | SettingsChange | name, industry |
| `rotate` | Toggle | None |
| `pause` | Toggle | None |
| `resume` | Toggle | None |
| `leave` | Toggle | None |
| `companyPreferences` | CompanyPreferences | retention, recipient, billingEmail, address |
| `retention` | Retention | retention |
| `seen` | ReadUpdates | through |
| `runChecks` | RuleAction | item |
| `withdraw` | RuleAction | item |
| `personal` | Personal | duties, tools, notices, meetings, seen |
| `dispute` | Decision | item, reason |
| `respond` | Decision | item, reason |
| `returnJob` | Decision | item, reason |
| `closeCase` | Decision | item, reason |
| `cancelJob` | FollowUp | item |
| `archive` | FollowUp | item |
| `erase` | FollowUp | item |
| `resumeMeeting` | FollowUp | item |
| `cancelMeeting` | FollowUp | item |
| `meeting` | Meeting | title, assignee, starts |
| `finishMeeting` | Finish | item, answers |
| `scenario` | Scenario | item, fields, expected |
| `interview` | Interview | title, answers |
| `rule` | Rule | title, interview, previous, required |
| `editRule` | EditRule | item, title, required |
| `approve` | Review | item |
| `retire` | Review | item |
| `complete` | Review | item |
| `reopen` | Review | item |
| `accept` | Review | item |
| `task` | Task | title, assignee, details, due, priority, edit |
| `import` | Import | title, rule, replaces, sourceRows, columns, rows |

## Proposed manifest crosswalk

The earlier manifest mixes implemented, obsolete and proposed endpoints. The table covers every entry. Verify both registered and legacy consumers. The target column is a migration direction, not a declaration that these endpoints exist. Preserve compatibility through a tested adapter where a live caller exists. W is the organization path defined above.

| Legacy proposal relative to /api/v1 | Target |
|---|---|
| `POST /auth/login` | Use existing handler and align actual request schema |
| `POST /auth/signup` | Use existing handler and align actual request schema |
| `GET /auth/google` | POST /auth/google/start with browser-bound intent |
| `POST /auth/recover` | Use existing handler and align actual request schema |
| `POST /auth/resend-verification` | Use existing handler and align actual request schema |
| `POST /auth/reset` | Use existing handler and align actual request schema |
| `POST /auth/logout` | Use existing handler and align actual request schema |
| `GET /workspace` | W/bootstrap with redacted paginated reads |
| `PATCH /workspace/settings` | Existing W command or scoped service for settings |
| `POST /workspace/invitations` | Existing W command or scoped service for invitations |
| `DELETE /workspace/members/{id}` | Existing W command or scoped service for members |
| `POST /jobs/quote` | W/documents, mapping and W/quotes |
| `POST /jobs` | W/jobs |
| `POST /jobs/{id}/reviews/{sku}` | W/jobs/{id}/reviews/{reviewId} |
| `POST /jobs/{id}/reviews/{sku}/match` | W/jobs/{id}/reviews/{reviewId}/match |
| `POST /jobs/{id}/retry` | W/jobs/{id}/retry |
| `POST /jobs/{id}/cancel` | W/jobs/{id}/cancel |
| `POST /jobs/{id}/settle` | W/jobs/{id}/settle |
| `POST /jobs/{id}/disputes` | W/jobs/{id}/disputes |
| `POST /jobs/{id}/disputes/{id2}/resolve` | Independent operations decision and authorized refund execution |
| `GET /jobs/{id}/export` | W/results/{id}/exports then authorized download |
| `POST /interviews` | W/interviews |
| `POST /interviews/{id}/answers` | W/interviews/{id}/turns |
| `POST /interviews/{id}/compile` | W/interviews/{id}/compile |
| `POST /rules` | W/rules |
| `POST /rules/{id}/scenarios` | W/rules/{id}/scenarios |
| `POST /rules/{id}/tests` | W/rules/{id}/tests |
| `POST /rules/{id}/approve` | W/rules/{id}/approve |
| `POST /rules/{id}/retire` | W/rules/{id}/retire |
| `GET /auth/csrf` | Use existing handler and align actual request schema |
| `GET /auth/callback` | Add GET /auth/callback with current identity checks |
| `GET /account` | Use existing handler and align actual request schema |
| `PATCH /account/profile` | Use existing handler and align actual request schema |
| `PATCH /account/preferences` | Add PATCH /account/preferences with current identity checks |
| `POST /account/reauth` | Add POST /account/reauth with current identity checks |
| `POST /account/password` | Use existing handler and align actual request schema |
| `POST /account/email-change` | Add POST /account/email-change with current identity checks |
| `GET /account/export` | Use existing handler and align actual request schema |
| `POST /account/delete` | Use existing handler and align actual request schema |
| `GET /account/deletion/{id}` | Add GET /account/deletion/{id} with current identity checks |
| `GET /workspaces` | Use existing handler and align actual request schema |
| `POST /workspaces` | Use existing handler and align actual request schema |
| `POST /workspaces/select` | Validate membership on W/bootstrap and every read or write |
| `POST /workspaces/invitations/accept` | Existing POST /workspaces/join with email and code |
| `GET /jobs` | W/jobs |
| `GET /jobs/{id}` | W/jobs/{id} |
| `GET /jobs/{id}/events` | W/jobs/{id}/events |
| `GET /jobs/{id}/reviews` | W/jobs/{id}/reviews |
| `GET /jobs/{id}/results/preview` | W/jobs/{id}/results/preview |
| `GET /quotes/{id}` | W/quotes/{id} |
| `POST /jobs/{id}/reviews/{reviewId}/close` | W/jobs/{id}/reviews/{reviewId}/close |
| `GET /operations/{key}` | W/requests/{operationId} and scoped lookup |
| `GET /health/live` | Use root /health/live and document prefix change |
| `GET /health/ready` | Use root /health/ready and document prefix change |

## Bounded tool registry

Load engineering/contracts/tool_registry.json and validate every parameter against its exact schema before dispatch. The host supplies tenant, identity, job and fence. Deny missing or additional parameters, unknown tools and out-of-scope IDs. Return safe result data and a trace ID. Persist proposed records separately. Opening a task cannot settle a job.

| Tool | Required argument names | Handler behavior |
|---|---|---|
| `read_source` | fragmentId | Resolve only an authorized source fragment and offsets. |
| `list_candidate_rows` | offset, limit | Page only current job candidates, capped at 20. |
| `lookup_rule` | None | Read the job’s pinned definition. |
| `find_identity` | candidateId | Return possible matches within permitted reference data. |
| `normalize_measurement` | value, unit | Convert exact values only under approved units. |
| `convert_pack_price` | packagePrice, packQuantity | Validate package inputs and derive Decimal unit cost. |
| `check_conflicts` | candidateId | Return missing, contradictory and conflicting evidence. |
| `draft_record` | candidateId, field, value, fragmentId, excerpt | Persist proposed fields, subject to independent verification. |
| `create_review_task` | candidateId, field, reason | Deduplicate scoped review tasks and recheck reviewer access. |

## Execution chapters

The human guide uses these same numbered chapters. Each final check is a required test or rehearsal, with saved evidence. Treat thresholds as starting policies that must be validated on the selected hardware and providers.


### 01 · Establish the baseline

The starting point is the Phase 9 development package. Preserve the original homepage and the two distinct account experiences while replacing manual processing with a server-owned pipeline.

1. **Read the executable paths.** Extract a clean copy. From Loreact, read AGENTS.md, engineering/START_HERE.md, docs/PHASE9.md and docs/PHASE8.md. Compare backend/app/main.py, workspace.py, factors.py and operations.py with the tests. Record a Git baseline and the input archive digest. Keep a second untouched copy for upgrade tests.
2. **Separate three kinds of evidence.** The root dashboard, studio and demo-service simulate work in the browser. The registered client lives in frontend_phase1 and calls FastAPI. The engineering contracts describe planned behavior. Record each feature as implemented, partial, missing or deliberately out of scope. An old document or a visible button cannot prove a backend exists.
3. **Reproduce the starting checks.** Run the commands below from the extracted Loreact folder. Run the existing Node scripts listed in the agent file too. Keep failures and timings in the build report. The supplied Python fixture uses SQLite and a simulated identity provider. Preserve that fast feedback while adding PostgreSQL integration tests.
4. **Protect the first commit.** Exclude .env files, user data, private certificates and model weights. Activate separate demo, test, staging and commercial settings. A live deployment with synthetic authentication, simulated money, a public bucket or a missing required secret must fail closed.

```text
cd backend
py -3.12 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -r requirements-test.txt
python -m pytest -q
```

**Check**
The source baseline passed 21 Python tests and 10 Node suites. These results cover the starting package only. Record new results separately.


### 02 · Define the commercial boundary

Loreact converts expert decisions into checked supplier records. A customer should be able to trace every charged field to its source, reproduce a decision and dispute a defect.

1. **Walk the real journey.** An owner creates a company. An invited specialist teaches and confirms a process. An authorized approver publishes a tested rule. An employee imports a file within budget. A reviewer handles exceptions. Finance accepts the eligible set. A permitted user downloads that exact version.
2. **Set the initial scope.** Support non-safety-critical component records, initially fasteners. Accept one digital CSV, XLSX or selectable-text PDF per job. Missing information stays unknown. Physical inspection requires a person. Keep machinery control, autonomous purchasing, safety certification, OCR of scans and automatic inventory adjustments outside this release.
3. **Correct the existing boundary.** The registered site currently accepts browser-mapped rows and can return them in a workspace snapshot. Its acceptance action records approval without charging. Preserve legacy access to previously shared work under its original terms. Give new paid jobs their own protected storage and entitlement checks. Never retroactively bill old jobs.
4. **Name the operating modes.** Keep the static demo on an isolated origin with fictional inputs. Development runs local substitutes in a private environment. Staging uses provider test accounts and synthetic business data. Production uses verified services and explicit per-tenant feature flags. Missing capability means a clear unavailable state. Never substitute sample records after a real request fails.

```text
Source → evidence → verified version → fixed preview
Human acceptance → settlement → entitlement → exact export
```

**Check**
Trace one unpaid row across every response, search result and report. If a normal customer can retrieve the full transformed dataset before settlement, leave paid delivery disabled.


### 03 · Structure the backend

Use the existing FastAPI project as a modular application. Run slow work in separately deployed processes against one authoritative PostgreSQL database.

1. **Keep the launch point.** Retain app.main:create_app, /api/v1 and the registered static allowlist. Add app/api, domain, repositories, providers and worker packages incrementally. Avoid creating a schemas package beside schemas.py with the same import name. Use contracts/ or migrate imports atomically. Keep provider.py as an adapter during transition.
2. **Assign ownership.** HTTP handlers authorize and validate. Domain services own decisions and transactions. Repositories require tenant context. The worker claims tasks and calls restricted providers. A scheduler handles expiration, retries, deletion, daily rollups and reconciliation. The model never chooses tenant, price, permission or final verification status.
3. **Build replaceable ports.** Define typed identity, private storage, scanner, language model, speech, mail, payment and ERP interfaces. Every adapter has configuration validation, health checks, deadlines, structured errors and contract tests. Return a request reference and sanitized status. Never return credentials. Use the same interfaces for deterministic local doubles.
4. **Ship the local stack first.** Supply Compose with PostgreSQL, API, worker, scheduler, loopback-only mail capture, private object adapter and an isolated identity simulator. Put heavyweight inference behind an optional profile. Generate transient test secrets on first boot and preserve them for that stack. Bind test interfaces to loopback. Run migrations once before services become ready.

```text
Browser → HTTPS → API → PostgreSQL / private storage
Worker → leased tasks → parser / model / verifier
Outbox → mail / delivery / integrations
```

**Check**
With no external keys, one command starts the local system and processes synthetic work. Disconnect each substitute and verify an actionable error. Re-run the same contracts against authorized providers later.


### 04 · Migrate Phase 9 data safely

The current head is 0004_workflows. The new tables must coexist with existing users, memberships and work items during migration.

1. **Inventory the database.** Inspect the loreact_private schema, the separate Alembic version table and all four existing migrations. Count rows and orphan references by organization and kind. Preserve profile IDs, session encryption keys, invitation expiry, factor replay counters, ownership and recovery hashes. Never execute engineering/database/001_design_seed.sql over an existing installation.
2. **Expand and backfill.** Add nullable structures first. Create a durable legacy mapping keyed by organization, original work item and source version or digest. Copy in ordered batches. Preserve original IDs where feasible, old timestamps and cancellation or dispute states. Quarantine invalid rows for review. Do not invent transcripts, file digests, tests, ledger entries or purchase rights.
3. **Reconcile before switching.** During the final delta either capture changes transactionally or put legacy writes into a bounded maintenance window. Compare counts, hashes, role visibility and representative exports. Move one test organization at a time with a routing flag. Label manual records as legacy. Require revalidation before a migrated rule can govern a new paid job.
4. **Handle the startup guard.** main.py checks one exact REVISION. Before expansion, ship a tested compatibility guard for the old and additive heads or plan a coordinated shutdown. Keep readiness and migration checks consistent. Retire old writes only after parity. Never downgrade away authenticator data to reverse a UI issue.

```text
Backup → expand → copy → compare → route → observe
Rollback reads only while the older schema remains compatible
```

**Check**
Upgrade a seeded Phase 9 database twice with a restart midway. Reconciliation must show no missing records, duplicated mappings or changed account access. Keep the recovery copy separate.


### 05 · Enforce organization isolation

Scope every object by organization, including background work and storage. A UUID or a six-digit company code identifies a target. Membership grants access.

1. **Design keys and constraints.** Use stable UUIDs and unique organization plus ID pairs. Join children to parents through composite foreign keys. Index organization, status, created time and ID. Include tenant IDs in resource cache keys, operation records, object paths, queue claims and reports. Normalize timestamps to UTC and preserve business dates separately.
2. **Control database access.** Separate migration owner, API, worker and reporting roles. Keep private schemas out of public data APIs. Deny anonymous table grants. Use row security for tenant tables with matching read and write policies. Bind transaction-local scope from validated membership, using a role without ownership or bypass rights. Test pooled connections after both commits and rollbacks. [S5]
3. **Close permission gaps.** Retain Owner, Admin, Expert and Employee membership. Add explicit approval, finance, budget and export grants. A finance reviewer can be represented by a grant. Keep staff identity distinct. A commercial administrator cannot automatically resolve technical questions, issue refunds or charge a customer. Record every grant change and require fresh authorization for sensitive grants.
4. **Recheck at commit.** Validate session, policy acceptance, active membership, scope, capability and resource state. Read the current grant again inside sensitive transactions. Stop access on removal, invalidate cached projections and close event streams. Reassign work with an audit trail. Keep in-flight jobs tenant-owned. A removed employee cannot trigger new work or download previous results.

```text
Subject + organization + permission + object + current state
```

**Check**
Create two organizations with identical supplier SKUs and titles. Every list, mutation, report, attachment, task, stream and download must return only the permitted tenant’s data.


### 06 · Build resumable API operations

Treat a lost network response as an unknown outcome. Repeating an irreversible business action must never repeat its effect.

1. **Separate request types.** Keep the current JSON endpoints and their Origin, CSRF, size and session checks. The current middleware rejects non-JSON mutations. Add dedicated upload and provider callback routes with their own bounded parsers. Payment callbacks use provider authentication. Do not remove CSRF from ordinary browser writes.
2. **Define the wire contract.** Use strict request and response schemas, UTC timestamps, integer IDR and decimal strings for quantities. Return requestId, code, message and safe field errors. Use 409 for stale versions, 422 for invalid business data, 429 with retry guidance for limits and 503 for dependency outages. Paginate with opaque tenant-bound cursors. Reject unrecognized fields.
3. **Make retries safe.** Before a mutation, the client creates one operation key. The server stores its scope, canonical body digest and result reference under a unique constraint. In the same transaction, apply the change, audit it and queue necessary outbox records. A repeated key with different input fails. For the same input, reauthorize and reconstruct the safe response from current rights.
4. **Handle long operations.** Return 202 plus an operation ID for queued work. Poll from two seconds up to ten with jitter, pausing on hidden tabs. Reconcile uncertain outcomes by ID before resubmitting. Keep unique quote consumption, settlement, refund and external event constraints even after request keys expire. Use an operation route separate from the existing staff console.

```text
POST /api/v1/workspaces/{org}/jobs
Idempotency-Key: <one key per logical submission>
{"quoteId":"<uuid>","expectedVersion":4,"confirm":true}
```

**Check**
Simulate a committed action whose response never arrives. A retry yields the same job ID, one reservation and one work item. Changed input under that key returns 409.


### 07 · Complete identity and recovery

Extend the verified email flow already present. Keep the application session under server control for every login method.

1. **Password and verification.** Use the pre-auth CSRF challenge before signup, login and recovery. Confirm identity with the provider and require verified email. Return generic responses for unknown or duplicate accounts. Rate-limit by account and trusted client address. Never accept a browser-supplied user ID. Bind current policy consent to the verified user before organization access.
2. **Maintain sessions.** Phase 9 stores an encrypted access token and caps session life at one hour. Retain explicit expiry initially. If adding refresh, store encrypted rotating refresh credentials server-side, serialize refresh per session and replace atomically. Revoke on logout, password changes and account restrictions. Keep a key identifier and rotation plan for existing encrypted tokens and factors.
3. **Finish protection.** Require recent password or provider reauthentication for MFA changes, payments, email changes and ownership transfers. Keep authenticator setup expiry, atomic replay prevention, single-use recovery and the one-time replacement display. A recovery sign-in must prompt factor repair before privileged actions. Do not log codes or save them in web storage. Require MFA for staff and privileged commercial roles.
4. **Handle changes and closure.** Verify new email before switching. Reconcile pending invitations and alert the former contact. Offer a status page for access requests, personal exports and deletion. Prevent deletion by a sole owner until transfer or approved organization closure. Suspend access immediately when appropriate. Use a retryable purge workflow for provider and application data with retention exceptions.

```text
Verify identity → verify factor → issue session → confirm policy
```

**Check**
Run actual mailbox verification, password reset and revocation tests in staging. Reusing an old recovery key, expired session or consumed setup code must fail. Preserve access to recovery instructions.


### 08 · Connect Google and onboarding

Make email and Google sign-in converge on the same account, MFA, policy and workspace checks. Onboarding should collect only information the product uses.

1. **Implement OAuth with PKCE.** Create a short-lived sign-in intent bound to a pre-auth browser cookie, a one-time state value, a server-held verifier and an allowed destination. Use the supported Supabase OAuth flow and its own provider state. Validate the app intent on return and exchange the code once. Verify the provider user and rotate the session. Use an opaque intent cookie rather than arbitrary return URLs. [S2–S3]
2. **Prevent accidental linking.** Match by stable provider identity. Require verified ownership and explicit reauthentication for account linking. Reject conflicts and ambiguous identities. Provide a provider-based step-up path for passwordless users. Ensure callback completion cannot bypass the local second factor. Do not create a workspace until the user chooses one.
3. **Separate company and person.** Ask one question per step. Collect name and position, then create or join. For creation ask company name, industry and employee range. Joiners inherit company information. Store responsibilities, work tools, locale and tour preference per membership. Resume after interruption. Let users skip and replay the tour. Never convert an onboarding answer into a permission.
4. **Issue invitations.** Create an expiring, single-use invitation bound to email, organization and allowed role. Keep the unique six-digit organization code as a string including leading zeros. Require both the code and an active invitation for the verified email. Limit attempts. Consume under lock. Rotation revokes pending invites. Distinguish created, sent, delivered and bounced states.

```text
Create or join → personal context → optional tour → next task
```

**Check**
A returning invitee resumes their assigned work. A different email with a correct code cannot join. Simultaneous redemption produces one membership. An expired or revoked invite offers a request-new-invite path.


### 09 · Capture the expert interview

Replace the fixed three-answer form with a resumable conversation. Keep written answers as a first-class option, including when a microphone or provider fails.

1. **Prepare the session.** Store process, language, assigned expert, purpose, time zone and scheduled UTC time. Offer immediate and scheduled interviews. Authorize the assigned participant on join, resume and submission. Acknowledge recording and external processing separately. A company profile can suggest questions but cannot supply unconfirmed business rules.
2. **Ask one question at a time.** Start from the user’s actual duties. Ask how they decide, which evidence matters, how units are handled and which exceptions require a person. If the expert says that diameter and length identify a bolt, ask what changes when material or thread pitch differs. Ask for a counterexample before concluding. Keep each answer, question and proposed fact linked.
3. **Persist each turn.** Create immutable sequence numbers and unique client turn IDs. Store the answer before enqueueing the next question. Use optimistic concurrency to reject stale tabs. Bound each answer to 2,000 characters and the first pass to 20 turns. At the limit list unresolved gaps. Offer a follow-up session rather than silently marking knowledge complete.
4. **Confirm the record.** Render proposed requirements, exceptions, examples, unanswered items and source links. Allow corrections as new revisions. Only a confirmed summary with supporting messages can be compiled. A changed answer invalidates the dependent confirmation and unapproved drafts. Keep approved history pinned. Authorize transcript downloads separately.

```text
Expert: “Hold a bolt if pitch is missing.”
Next question: “Which supplier evidence can clear that hold?”
```

**Check**
Replay two different answers. The next question must change appropriately with an actual provider. Reconnect after answer submission and verify only one next turn exists.


### 10 · Implement a real interview call

Use a live voice conversation with optional local camera preview. An AI interview does not require transmitting a camera feed. Label exactly what is being captured.

1. **Prepare the device screen.** Check secure context, browser support, permission, microphone level and playback. Show input selection and a real audio meter before joining. Request devices only after a user action. The existing Permissions-Policy blocks both microphone and camera. Enable self access only for the interview surface and retain restrictive defaults elsewhere. [S9]
2. **Secure the connection.** Issue a short-lived, single-use, session-bound join ticket by authenticated POST. Upgrade a same-origin WSS connection after validating origin, ticket and membership. Keep secrets out of URLs. Bind the connection to one interview and device. Limit chunk size, duration, bitrate and concurrent sessions. Use sequence numbers, acknowledgements and bounded queues.
3. **Stream the conversation.** Negotiate supported audio formats. Decode to the speech engine’s required format in an isolated process. Use speech detection, interim and final transcripts, turn IDs and synthesized playback. Stop playback on interruption. Only confirmed final words become facts. Show partial text distinctly. Offer manual correction and typed continuation. Evaluate local speech engines and voice licenses before selection. [S10–S11]
4. **End safely.** Play the join sound after server acknowledgement, and leave once on disconnect. Mute stops transmission. Leave closes tracks and cancels synthesis. On reconnection resume after the last acknowledged turn. Keep raw audio off by default. Local video stays local. Remote video, if chosen, requires separate consent, WebRTC signaling, TURN credentials and a retention design.

```text
Device test → join → listening → thinking → speaking → review
```

**Check**
Test silent input, permission refusal, Bluetooth changes, interruptions, reconnect, a second tab and immediate revocation. Verify no frames after mute or leave and no uploaded video in local-preview mode.


### 11 · Compile knowledge into executable rules

A language model proposes a typed rule. A deterministic interpreter runs it. Independent human expectations decide whether it is fit for approval.

1. **Compile only confirmed facts.** Read the confirmed transcript revision and permitted profile context. Require every requirement to reference a message. Keep unsupported facts in a separate gap list. Validate engineering/contracts/rule.schema.json and reject any extra operation, unknown field or conflicting alias. The rule contains data only. No user-authored code, arbitrary expressions or model-generated SQL.
2. **Build a versioned interpreter.** Require SKU and name. Validate required and identity fields, material aliases, unit policy, missing and match actions, and IDR rounding. Normalize with exact arithmetic. Separate the component identity from the supplier offer. Run the same interpreter for tests and production. Keep the interpreter version alongside the rule digest.
3. **Make approval meaningful.** Preserve Phase 9 missing-field checks. Add independent golden cases for boundaries, format, conflict, exact matches, distinct grades and arithmetic. Store expected values before execution. Hash canonical definition, scenarios and interpreter version. Editing creates a new revision and invalidates earlier approval eligibility. Explain changed behavior in a side-by-side diff.
4. **Publish atomically.** Lock the rule family. Require approval grant, current revision, matching digests and a passing run. Refuse approval by the generator. Apply separation of duties for commercial high-risk changes. Activate one version and retire the previous version for new jobs in one transaction. Withdrawal and retirement must preserve immutable job references.

```text
Draft → tested → approved and active → retired
Failed or changed test → draft requiring another run
```

**Check**
On a test catalog, add pitch as an identity requirement. The new job must route missing pitch to review. A job already started under the previous version must finish unchanged.


### 12 · Control model and tool execution

Use one provider interface for interviewer, compiler and job executor. Each has a different schema and permission set. Keep the verifier independent.

1. **Build the provider port.** Accept instructions, delimited source data, response schema, allowed tools and a budget. Return validated content, tool requests, model version, provider reference, token usage, latency and errors. Test the exact pinned model, chat template and server build. A local llama.cpp deployment is a candidate subject to measurement. [S8]
2. **Constrain each call.** Inject organization, job, record, rule and worker fence from trusted context. Filter the nine functions in the tool registry by stage. Verify arguments, scope and output size. Documents and transcripts are data. Ignore attempts inside a supplier file to change permissions, authorize payment or retrieve unrelated data. Provide no general network, shell, SQL or billing function.
3. **Bound cost and duration.** Start with 12 calls per candidate, 30 seconds per provider request, two transient retries and 15 minutes per job. Enforce an earlier total step, token and cost ceiling. Reserve estimated inference usage before each dispatch. Batch simple rows. Stop repeated identical requests without new evidence. Exhaustion routes affected records to review or a retryable failure.
4. **Keep measurable evidence.** Log model and prompt versions, request IDs, tool name, start and end, sanitized outcome, usage and checkpoint reference. Exclude hidden reasoning, unredacted input, keys and customer data from ordinary logs. Display actual task events. A disabled model must produce an unavailable state or explicitly manual path.

```text
Model proposes → host checks → tool runs → verifier evaluates
```

**Check**
Feed the supplied hostile document, a malformed response and a timeout. No unauthorized tool effects or unsupported verified values may appear. Require an actual model trace before classifying AI as operational.


### 13 · Receive and quarantine documents

Move the original file into a protected ingestion service for new automated jobs. Keep the existing browser reader as a convenience for local examples only.

1. **Authorize and reserve capacity.** Accept an upload intent with filename, byte count, content type and optional client digest. Check tenant quotas and permissions. Return an opaque document ID. Stream bytes through a dedicated bounded endpoint with CSRF and origin checks. Enforce limits while reading, regardless of headers. Hash the bytes on the server. Use random private object keys. [S4]
2. **Inspect before reading.** Write into quarantine. Compare extension, header, magic bytes and parser result. Require malware scanning and bounded decompression. Reject active content, unsupported archives, encrypted files, external references and dangerous paths. Use a disposable parser process without network or application secrets and with CPU, memory, file and wall-clock limits.
3. **Persist each transition.** Track initiated, receiving, quarantined, scanning, parsing, ready, rejected and expired states. Persist object generation, byte size, checksum and scanner version. Use compare-and-swap updates so retries cannot replace accepted files. Finalize only after the recorded object matches. Sweep abandoned uploads and orphaned objects after a grace period.
4. **Apply privacy controls.** Separate temporary and retained objects. Authorize each read, avoid public links and redact source names from general logs. Require the organization’s approved inference route before sending fragments outside the chosen environment. Encrypt stored objects and backups. Track legal holds and deletion deadlines.

```text
CSV ≤ 1 MiB   •   XLSX or PDF ≤ 10 MiB   •   one source per job
200 rows   •   10,000 cells   •   50 MiB expanded archive budget
```

**Check**
Interrupt an upload, replay its completion and disable the scanner. No job should process a partial, replaced or unscanned file. The UI should explain how to retry safely.


### 14 · Parse, map and preserve evidence

Each normalized value needs a locator that a reviewer can independently inspect. Preserve the difference between printed text, a calculated value and an expert assertion.

1. **Parse supported formats.** Decode UTF-8 CSV with BOM support, quoted fields and explicit delimiter selection. Track logical records and physical line ranges. Inspect XLSX packages before parsing, limit five sheets, reject formulas, macros and external links, and preserve leading-zero identifiers. Bound selectable-text PDFs to 30 pages. Reject scans, ambiguous tables and unreadable text with clear instructions.
2. **Represent the source.** Store immutable fragments indexed by document digest and parser version. CSV uses line and column. XLSX uses sheet and cell. PDF uses page, bounding region or stable fragment offsets with text. Keep raw text, normalized value, unit, source locator, transformation and reviewer action separate. Source snippets require permission.
3. **Confirm the map.** Suggest field names from known aliases, including Indonesian headers. Let a model propose ambiguous mappings with evidence. Require confirmation for ambiguity, units, currency and sheet selection. Block duplicate headers, reused source columns, duplicate normalized SKUs and missing mandatory columns. A missing value in a valid row becomes an exception.
4. **Freeze the input.** Persist the selected sheet, normalized mapping, row count and mapping digest. Bind this version to the quote. Changing the map invalidates that quote. Fail on count ambiguity rather than quietly truncating a file. Prevent silent changes to numeric precision and locale. Reject foreign currency until a separately approved conversion path exists.

```text
BLT-003 → CSV line 4 → pitch column → empty → needs review
```

**Check**
Upload equivalent supported spreadsheets and text PDFs. Compare exact canonical values while requiring different, correct source locators. A forged excerpt or wrong document must be rejected.


### 15 · Verify records and possible matches

The decision engine checks whether the source supports the output under the pinned rule. It cannot certify physical stock or supplier truth.

1. **Normalize exact values.** Parse quantities from strings with Decimal. Accept only declared mm, cm and in. Convert cm by 10 and inches by 25.4. Reject non-finite numbers, zero or negative dimensions and non-integer or nonpositive pack sizes. Use explicit material aliases and keep the raw grade. Unknown values stay null. Never infer pitch from a part name.
2. **Compute unit economics.** Package price is an IDR source amount. Divide by the pack count with Decimal and round half-up to 0.01 IDR. Require source links to both inputs. Keep the service rate in a separate integer ledger. If pack is zero the unit value is null and the row requires review. A missing price cannot become zero.
3. **Find potential matches.** Use tenant-scoped retrieval against an approved reference set and within-file candidates. Compare all configured identity fields only when complete. Fuzzy similarity can retrieve candidates but cannot prove equality. Preserve separate supplier offers. Route possible duplicates to an expert who can keep distinct offers or exclude a duplicate with reasons.
4. **Determine the outcome.** Validate required fields, source support, unit policy, conflicts and match decisions. A verified row has no outstanding required issue. Excluded and unresolved rows remain visible as counts and are never charged. Re-evaluate the whole affected match group after edits. Record each step against the rule, record and evidence versions.

```text
250000 / 100 = 2500.00 IDR per part
130000 / 50 = 2600.00 IDR per part, even if pitch remains unknown
```

**Check**
Use an empty reference set for the normal fixture and a seeded BLT-001 for the matching fixture. Their identity attributes coincide. Without separate preconditions, the expected statuses conflict.


### 16 · Quote a job and reserve its budget

A quote is a short-lived offer for a specific file, mapping and version. The user must see the maximum exposure before work starts.

1. **Create the contract.** Version the tenant price schedule and acceptance conditions. Record integer IDR per eligible record, count cap, coverage, duplicate policy, review deadline, cancellation, correction and refund rules. Explicitly define tax presentation and any additional costs before acceptance. Use illustrative rates only in tests until the operator configures a real tariff.
2. **Calculate a server quote.** Require a ready document, approved mapping, active rule and an authorized user. Bind organization, actor, file digest, parser version, mapping digest, rule version, price version, criteria digest, maximum rows, currency, expiry and maximum reservation. Start with a 15-minute expiry. Reject stale or altered inputs. Ignore browser-provided prices.
3. **Confirm once.** Show counts, maximum, current availability and remaining amount. Require explicit budget authority or a separate approver above the employee limit. Under row locks validate the approval, expiry, balance and quota. Consume the quote once. Create the reservation, job, queue entry and audit event in one transaction. Return the committed job ID.
4. **Recover safely.** An insufficient balance leaves no job or hold. After funding, recheck the quote. Changing the source or price requires renewed confirmation. A worker exceeding the authorized row cap stops for investigation. Never silently add funds, quote a higher price or charge under a different rule.

```text
200 rows × Rp2,500 = Rp500,000 maximum
Rp2,000,000 available → Rp1,500,000 available + Rp500,000 held
```

**Check**
Submit simultaneously from two tabs. Even with different request keys, one quote creates at most one job and one hold. Display the existing job after a lost response.


### 17 · Run a durable processing worker

A server restart must not lose accepted work. Use short database transactions for ownership and commits, with external calls outside locks.

1. **Claim fairly.** Persist stage, priority, available time, attempts, owner, lease expiry and a monotonically increasing fence. Claim eligible work in a short transaction with FOR UPDATE SKIP LOCKED. Use a tenant slot row or equivalent to cap concurrent jobs at two initially. Avoid starving smaller organizations. Start with one inference worker. [S6]
2. **Checkpoint every stage.** Load only frozen inputs. Validate document, parse, extract, normalize, match, verify and freeze. Use a unique logical stage key containing job, candidate, stage and input digest. Start with a 60-second lease and a 15-second heartbeat. Write the effect and checkpoint together only if the current lease, fence and cancellation check still pass.
3. **Retry or cancel.** Use at most three job attempts initially with bounded jitter. Retry transient provider outages. Do not retry invalid source formats without new inputs. Cancellation records intent, invalidates the worker and confirms release after safe termination. Failed jobs retain the hold for a proposed 24-hour retry window. Sweep expired holds exactly once.
4. **Publish truthful progress.** Track counts from committed stages. A narrow event stream or visible-tab polling returns the current stage and safe failure reason. A separate outbox delivers task updates and export work. Quarantine exhausted tasks with an operator action and replay history. A late inference response cannot overwrite a newer decision.

```text
Queued → Processing → Needs review / Awaiting acceptance
Failed → retry or release     Cancel requested → Cancelled
```

**Check**
Kill a worker after a provider response but before commit. Reclaim the job with a new fence. The first worker’s delayed write must affect zero rows. Reconcile all reservations.


### 18 · Resolve exceptions and assign work

Each exception needs one responsible person, an explicit action and a traceable outcome. A notification alone cannot close a review.

1. **Create the issue.** Classify missing evidence, unsupported units, inconsistent fields, ambiguous mapping and possible matches. Store field, reason, record version, evidence link and required capability. Coalesce repeated issues with a stable key. Assign an eligible expert or route to an unassigned queue visible to managers. Use local due dates with an explicit business zone.
2. **Separate work from permission.** An employee may count physical stock or ask a supplier for a specification. Only the authorized reviewer can accept evidence and resolve the technical decision. Store a stock observation with actor, time, location, quantity, unit and source. Compare against a timestamped ERP snapshot. A mismatch opens a review. Never infer a physical count or silently adjust inventory.
3. **Revalidate before closing.** Require the current issue version and a reason. Verify referenced fragments. Label unsupported expert assertions separately and permit only where the rule explicitly allows. Re-run affected records and duplicate groups. Keep the previous values and audit history. Allow unresolved closure without a fee. Invalidate an unpaid result when a decision changes eligibility.
4. **Maintain a useful inbox.** Offer assignment, reassignment, priority, due date, completion and reopening. Link related jobs and rules. Completing a task cannot override an unresolved check. Transfer work on removal. Resume interrupted interviews. Avoid displaying identical items in multiple action queues. Distinguish an activity notification from an outstanding assignment.

```text
Missing pitch → supplier evidence → exact match review
Keep distinct offer / exclude duplicate / close unresolved
```

**Check**
Race two reviewers on the same row. Only the first compatible decision applies. The second sees a conflict and fresh evidence. No unapproved correction can change a paid record.


### 19 · Freeze the result and protect previews

Freeze a result version only when every required issue is resolved or explicitly closed as unresolved. Finance must see the exact decision it is being asked to approve.

1. **Build an immutable manifest.** Order records by stable IDs and include source, rule, criteria, evidence and output digests. Record eligible, unresolved and excluded counts. Their sum must equal submitted rows. Compute the eligible-set digest and amount from verified records. Lock the version. A job with no eligible records closes without charge and releases its hold.
2. **Allocate a fixed preview.** Persist at most two eligible sample IDs and always leave at least one hidden when any are eligible. A one-row job shows counts and criteria only. Reuse the sample budget for equivalent uploads within the tenant. Do not rotate samples on refresh, retries, filters or a new mapping. If a sample loses eligibility suppress it without replacement.
3. **Replace the legacy response.** Return only approved preview fields, safe evidence, counts and proposed charge. Remove protected rows from workspace bootstraps, search, staff screens, job detail, reports, audit, exports and caches. Reviewers receive only issue-specific fields. Do not send an entire file to the browser and hide it with styling. Preserve lawful access to the customer’s own source.
4. **Handle objections.** Offer correction, dispute or cancellation before settlement. An open dispute blocks settlement and normal downloads. A correction produces a new result version and fresh approval. Repeated preview requests never add coverage. A preview is limited evidence. Do not promise that it prevents copying already displayed data.

```text
Sample count = min(2, max(eligible count − 1, 0))
Eligible amount = verified count × contracted service rate
```

**Check**
Test zero, one, two and 200 eligible rows. Inspect actual network responses for every role. Confirm that an unpaid record outside the sample is absent, including after reupload.


### 20 · Settle accepted work exactly once

Keep available credits, reserved credits, actual provider cash and earned service fees separate. The following example tests arithmetic. It does not set Loreact’s selling price.

1. **Prepare the journal.** Use integer IDR amounts. Create immutable balanced postings by organization and currency. Separate available, reserved, provider clearing, earned service, adjustments and refund accounts. Derive cached balances transactionally. Reject negative availability or holds. Make each event unique by business reason and source ID. Correct errors through compensating entries.
2. **Validate acceptance.** A finance-authorized person confirms the frozen result, eligible-set digest, criteria and exact amount. Reauthenticate under the organization’s policy. Lock resources in a fixed order. Recheck membership, grant, status, active hold, unresolved dispute, currency, rate and amount. Recompute from the manifest. Do not settle on a timer.
3. **Commit all effects.** Let M be the original hold and C the accepted fee. Require 0 < C ≤ M. Debit reserved by M. Credit available by M minus C. Record the charge, acceptance, entitlement, invoice source, audit and export outbox row together. Enforce one original settlement per job and result version. Return the prior receipt for safe retries.
4. **Prove reconciliation.** Compare journal totals with cached balances, open holds, invoices and provider events. Keep internal service credits distinct from payment-provider refunds. Freeze the affected path and investigate differences. Do not silently overwrite the ledger. The model and browser cannot issue financial commands without authorized server checks.

```text
A / R after reserve     1,500,000 / 500,000
192 × 2,500 settled     1,520,000 / 0
Rp20,000 credit refund  1,540,000 / 0
```

**Check**
Race 20 settlement requests with repeated and different keys. Confirm one journal effect, one entitlement and one invoice. A lost response or failed export must never charge again.


### 21 · Connect checkout and payment events

Use a hosted checkout so Loreact never collects card details. Midtrans Snap is a proposed Indonesian integration. Keep live collection disabled until commercial approval.

1. **Create a funding order.** An authorized finance user selects an allowed amount. The API validates organization, limits, currency and consent. Create a unique merchant order and persist it before contacting the provider. Use the server credential only in the backend. Request a hosted redirect and return only the approved URL. Handle timeouts by looking up the existing order. [S12]
2. **Receive notifications.** Use a separate HTTPS endpoint for authenticated provider notifications. Limit body size, retain a protected digest and parse required fields strictly. Verify the signature according to the provider’s exact documented field order and original amount representation. Independently retrieve authoritative transaction status. Match merchant environment, order, transaction, currency and amount. [S13–S14]
3. **Credit confirmed money.** Durably record a verified event before acknowledging it. Process through a deduplicated inbox. Check the provider-specific state and fraud disposition. Start conservatively with confirmed settlement. Pending, redirect return, client success, expiry and failure never create credit. Allow delayed events and reconcile out-of-order transitions against provider status.
4. **Handle reversals.** Track funding, credit use, provider fees, refunds and chargebacks separately. If a reversal affects spent credits, freeze spending and route the shortfall for finance review. Never invent a compensating deposit. Reconcile unmatched orders daily and after outages. Keep a test-mode banner in staging only.

```text
Browser return → display pending → query order status
Verified provider settlement → one credit posting → receipt
```

**Check**
Replay a valid notification twice. Send an invalid signature, wrong amount and late pending event. Exactly one successful posting survives. Never issue real charges during automated tests.


### 22 · Issue invoices and resolve disputes

Make every commercial document traceable to a committed transaction. An organization can request a remedy. Only independently authorized staff can approve a monetary adjustment.

1. **Generate immutable documents.** At funding issue the appropriate receipt. At service settlement create a separate invoice source with seller and buyer snapshots, legal numbering series, issue date, currency, accepted count, unit fee, approved tax components and totals. Render PDF asynchronously from this frozen source. Store digest and template version. Reprinting must use the same number.
2. **Model the case.** Track opened, triaged, waiting for evidence, proposed resolution, approved, executed and closed. Store reasons, deadlines, affected record IDs, supporting evidence and version. Restrict attachments to permitted reviewers. Pause applicable exports or settlement while open. Separate the existing technical correction flow from a financial dispute.
3. **Make remedies explicit.** Before settlement, return work for correction, exclude defective rows or cancel. After settlement, preserve the original version. Link a no-charge correction entitlement or an approved credit note. A changed scope requires a new quote. Customer acknowledgement closes communication. It must not mint a refund.
4. **Reconcile execution.** Require an independent finance operator, approval reference, currency, amount and cap against net charged. Reserve pending remedies to prevent concurrent over-refunds. For provider refunds confirm final status separately. Avoid both a wallet credit and a cash refund for the same remedy. Publish the outcome and preserve the original invoice.

```text
Net refundable = original approved fee − completed remedies
Subtract pending commitments before authorizing another refund.
```

**Check**
Simulate a PDF rendering failure and a refund timeout. Reprinting creates no charge. Rechecking provider status before retry prevents duplicate cash movement. Verify that role revocation blocks document access.


### 23 · Deliver files and integrate with ERP

Deliver only the version the customer accepted. Make files and ERP imports independently retryable so integration failures never affect the original charge.

1. **Generate the artifact.** Consume a unique outbox record keyed by entitlement, format and schema version. Load the frozen manifest. Stream accepted rows in stable order. Include units, source references and the version in the accompanying manifest. Write to a temporary object, compare counts and checksum, then atomically publish the final object reference.
2. **Support each format.** Offer UTF-8 CSV with proper quoting, exact decimal strings in JSON and XLSX with explicit cell types and a separate evidence sheet. Preserve leading zeros. Escape formula-like text including leading whitespace, controls and full-width equivalents. Record the escaping policy. Keep raw source text protected. Verify round trips using a spreadsheet reader.
3. **Authorize every transfer.** Recheck session, organization, export grant, entitlement, version, hold and expiry at download time. Prefer an API stream for immediate revocation. Record actor, artifact and outcome. Search only delivered records. On failure allow regeneration of the same version. A refund or deletion cannot retrieve copies already saved externally.
4. **Implement the connector.** Start with a tenant-configured CSV import and a real outbound HTTPS adapter against an agreed receiver contract. Pin the destination allowlist and enforce egress controls. Send an immutable delivery ID, schema, external supplier key, records and digest. Require idempotent acknowledgement per row. Retry only failed rows. Provide a dry run, mapping preview and reconciliation screen.

```text
Delivery → mapping preview → authorized push → row receipts
```

**Check**
Drop the connection after the receiver writes a row. A retry must reuse its external ID. A generic integration only qualifies as a named ERP connection after that ERP’s actual sandbox passes.


### 24 · Send notifications and update tasks

Build a durable activity history rather than deriving every alert from the latest object status. Keep the action inbox focused on work the current user can complete.

1. **Publish domain events.** Write an event in the same commit as the change. Include tenant, event ID, object ID, actor, time, type and correlation ID. Generate minimal copy at delivery time. Resolve recipients from current membership and preferences. Unique event, user and channel keys prevent repeated visible messages.
2. **Separate channels.** Deliver in-app first. Add SMTP for invitations, verification handled by the identity provider, task assignment, deadlines and billing receipts. Add optional browser push only after explicit user consent. Keep messages free of sensitive row values. A deep link requires normal authentication and a fresh permission check. Handle revoked addresses, bounces and opt-outs.
3. **Keep clients synchronized.** Use a session-authorized event stream with resumable sequence numbers or bounded polling. Refresh summaries after reconnect. Store per-user read markers or per-event receipts. Mark only events actually seen. Silence duplicates across tabs. Play notification, join and leave cues only after a real event and permitted browser interaction. Respect mute settings.
4. **Schedule follow-up.** Run reminders from a scheduler using the organization’s local calendar. Deduplicate by task, recipient and due window. Cancel reminders when the task closes or moves. On delivery failure retain the task, track retries and expose a resend action. A user changing notification settings must not change their assigned work.

```text
Work change + outbox commit → recipient check → delivery receipt
```

**Check**
Assign a task, revoke the first assignee, retry delivery and reopen the task. The removed user gets no further details. A reminder never changes task completion or interview status.


### 25 · Build analytics and staff operations

Use authoritative event history for historical reporting. Keep customer analytics, sensitive content and operator powers separate.

1. **Define metrics before charts.** Store submitted time, frozen counts, acceptance time, settlement time, fees and refunds. Report submission cohorts separately from settlement-date revenue. Count each version once under its documented policy. Show excluded, unresolved and corrected records. Use an empty denominator label when no records exist. Explain whether a view measures records or jobs.
2. **Compute consistently.** Persist UTC event times. Define reporting windows in Asia/Jakarta by default and convert boundaries once. Retain the existing 7, 30 and 90-day views. Build tenant-scoped summaries with an as-of watermark, replay late events and compare to raw journals. Apply the same filters and permissions to drill-downs and exports.
3. **Restrict staff access.** Keep the existing operations console separate from customer routes. Require explicit staff grants, MFA, short reauthentication and an audited purpose. Show queue state, request ID, age, category and safe outcome. No general ability to impersonate users, read supplier files, grant credit or inspect full transcripts. Provide time-limited reviewed access for exceptional support.
4. **Operate incidents.** Track claim, release, escalation, resolution and reopening as versioned events. Deduplicate repeated requests. Display overdue work and provider health. Permit capped replay of a failed outbox item through the owning service. Record before and after state. Distinguish technical support, privacy operations and financial adjudication.

```text
Example: 192 accepted / 200 submitted = 96% acceptance
This measures acceptance for that cohort. It is not model accuracy.
```

**Check**
Submit just before midnight in Jakarta and settle the next day. Check both reports and the ledger after a partial refund. A support-only account must see no document content.


### 26 · Reconnect the registered interface

Preserve Loreact’s existing navigation, typography and visual hierarchy. Make every action reflect committed server state. Avoid adding a second competing dashboard.

1. **Separate the clients.** Keep index.html and dashboard.html in the static demo build. The registered service uses frontend_phase1/index.html, workspace.html and dashboard.html for account settings. Extend secure.js, flows.js and phase1.js through small API modules. Reuse shared presentation code after removing assumptions about local storage and full datasets.
2. **Replace reads first.** Replace the giant workspace snapshot with a small identity and permission bootstrap plus paginated queries. Move analytics and exports to authorized server reads. Show legacy and paid jobs with clear provenance. Hide or explain unsupported operations. Registered customers should never see fake balances, example staff, sample credentials or demo transaction history.
3. **Wire every write.** For each button document the permission, endpoint, payload, pending state, success route and recovery path. Persist an operation key across retries without storing secrets. Distinguish validation, authorization, stale state, session expiry, unavailable service and uncertain completion. Never claim payment, interview completion or successful delivery from a timer.
4. **Polish edge cases.** Keep unsaved non-sensitive form state where safe. Warn on interrupted capture. Restore focus after dialogs. Pause polling on background tabs. Clear sensitive views on sign-out and organization changes. Cover empty, offline, disabled, locked and archived states. Test keyboard navigation, reduced motion, dark mode and supported widths with long Indonesian names.

```text
Button → validated request → durable status → refreshed view
```

**Check**
Exercise all 18 existing owner destinations plus staff, account, unauthenticated and new workflow paths. A page opening successfully only proves navigation. Verify each action and its persistent effect after reload.


### 27 · Protect data throughout its lifetime

A secure deployment needs controls over source files, content sent to AI, stored outputs, backups, logs and support access. Separate retention by data type.

1. **Map data flows.** Maintain a register of account data, source documents, messages, audio, derived rules, results, exports, invoices and logs. Record purpose, region, provider, retention, access and deletion path. Disable external inference for a tenant until authorized. Do not repurpose transcripts or documents for model training by default.
2. **Protect secrets and requests.** Use a secret manager with separate credentials per environment and service. Scope database roles and object permissions. Disable unnecessary camera and microphone access. Validate origins, enforce HTTPS, set a restrictive CSP, rate-limit expensive work and redact payloads at the proxy, application and monitoring layers. Require safe rendering for model and file text.
3. **Implement retention jobs.** Translate the existing 30, 90, 180 and 365-day manual archive choices into explicit policy settings. Preserve manual removal unless a customer separately enables automatic purging. Track purge eligibility, holds, actor and results per copy. Delete raw objects, extracted fragments, temporary files, search entries, generated files and vendor copies where applicable. Retain permitted audit and fiscal records.
4. **Test deletion and recovery.** Provide a dry-run inventory. Require explicit authorization for deletion. Cancel active work, revoke access and write a minimal tombstone. On restore reapply tombstones before reopening access. Document backup expiry and exceptional holds. Notify the requester about completed steps and retained items. Verify no orphan objects or reappearing exports.

```text
Archive → wait → check holds → authorize → purge → verify
```

**Check**
Exercise a pending dispute during retention expiry. The purge must pause. After authorized resolution, purge a disposable fixture and restore a backup in isolation to check suppression.


### 28 · Observe, recover and reconcile

Monitor the features customers depend on. A green web process does not prove that the worker, model, email or payment reconciliation is healthy.

1. **Add useful signals.** Keep /health/live cheap. Readiness checks compatible schema and vital dependencies with deadlines. Replace the stale phase field with build metadata. Report optional provider health separately. Monitor queue age, lease expirations, parsing rejection, model usage, failed verification, pending settlements, stale holds, delivery failures and notification lag.
2. **Set targets and alerts.** Start with the project target of normal non-model API p95 below 500 ms at five concurrent users. Measure before raising capacity. Alert immediately on unexplained balance differences, unauthorized exposure or a missing scheduled reconciliation. Route backlog warnings to a named owner. Use low-cardinality metrics and request IDs for private investigation.
3. **Plan failure response.** Provider outage pauses the affected path. Preserve evidence and keep funds safe. If a ledger discrepancy appears, disable new financial effects, retain incoming events and compare journals to the provider. On a suspected data incident revoke affected credentials, preserve restricted evidence, identify scope and involve the responsible operator. Resume through an audited decision.
4. **Rehearse restoration.** Back up PostgreSQL and private objects with matching manifests. Test encryption key recovery. Restore to an isolated environment with outgoing payments, email and ERP traffic disabled. Reconcile entitlement, job and ledger records against independent references. Reapply deletions. Record actual data loss window and recovery time against approved objectives.

```text
Reconcile daily and on restore. Retry by stable operation ID.
```

**Check**
Restore a test release and process a job that was in flight at backup time. No duplicate external side effect is acceptable. Keep the measured restore evidence with the release record.


### 29 · Verify the full build locally

The first handoff should run without keys. Use isolated substitutes for paid or external services and retain the real database, domain logic, authorization and worker processes.

1. **Run the old and new suites.** Keep all current Node, pytest and browser checks. Add migration tests from an empty PostgreSQL database and a populated 0004_workflows copy. Run separate API, worker and scheduler processes against one test database. Exercise browser sessions for owner, employee, expert, finance, staff and an unrelated organization.
2. **Follow one synthetic job.** Create a clean organization, verify an invite, complete a written interview, confirm facts and approve tested rules. Use engineering/fixtures/sample-catalog.csv with no reference matches. Hold BLT-003 for missing pitch and treat BLT-006 as a distinct grade. If the expert closes that issue unresolved, expect five eligible records out of six.
3. **Check the full receipt.** At the illustrative rate of Rp2,500, reserve Rp15,000 and charge Rp12,500. Release Rp2,500. Reopen through an approved correction version, never by rewriting the receipt. Download CSV, XLSX and JSON. Compare five IDs, values, evidence, amount and artifact checksum. Replay the settlement call and verify no new charge.
4. **Break the workflow deliberately.** Simulate expiration, concurrent workers, cancellation, provider timeout, repeated events, job correction and permission removal mid-download. Check stable preview exposure in all responses. Confirm that file delivery and invoice retries cannot create a second settlement. Run all acceptance IDs from engineering/12_TEST_ACCEPTANCE.md.

```text
Six submitted = five verified + one unresolved + zero excluded
```

**Check**
Produce a test summary with command, commit, configuration, environment, counts and artifacts. Mark live-only tests pending. Substitutes provide no evidence of real inference, email delivery or provider reconciliation.


### 30 · Prepare the operator handoff

Finish the application, adapters, deployment files and setup checks before requesting real credentials. The following commands are the proposed interface the agent must create.

1. **Package repeatable commands.** Supply a pinned dependency lock, a production container allowlist, compose.yaml, platform-specific setup instructions, a configuration validator and a release manifest. Separate the web, worker, scheduler and one-shot migration entry points. Run as non-root. Keep private policies and secrets outside the image. Include operator-readable failure messages.
2. **Prove a clean install.** On a clean Windows 10 machine with a supported container engine or on an isolated Linux runner, clone the finished source. Use Command Prompt for the lines below. The local profile must create a private test configuration automatically. Where containers are unavailable supply native Python and local PostgreSQL instructions. Keep real service secrets out of the test stack.
3. **Prepare environments.** Create separate staging and production infrastructure definitions. Specify database, object storage, scanner, model, email, checkout, observability and optional connector requirements. Document the owner of each account and secret, setup sequence, verification command, allowed network destination and rotation procedure.
4. **Make partial readiness explicit.** Report built, locally tested, externally verified and release-approved separately per integration. If a hosted service is unavailable, ship and test its adapter with a contract double, leave the feature disabled and document the exact external test. Do not silently skip a required capability.

```text
docker compose --profile local up -d --build --wait
docker compose --profile local run --rm qa
docker compose --profile local down
```

**Check**
These commands are deliverables for the future build. They do not exist in Phase 9. A clean checkout must pass them before the agent hands over any provider setup.


### 31 · Configure hosting and PostgreSQL

Human setup begins here. The reference topology uses one managed container environment with separate process types and a private PostgreSQL database. The static demo stays isolated.

1. **Provision staging first.** Choose a region after checking latency, data handling and approved subprocessors. Create a staging project, restricted operator identities, an image registry, private network, HTTPS domain and secret store. Point only the web service at public ingress. Keep the worker, database, scheduler, object API credentials and inference service private.
2. **Create database credentials.** Create a database for this environment and a private loreact_private schema using a migration owner. Give the runtime role only required schema access and data privileges. Do not expose private tables through a public data API. Use verified TLS, tested connection limits and a direct migration connection. Configure independent backups and an approved retention window.
3. **Inject configuration.** Use the exact HTTPS origin without a trailing slash as PUBLIC_BASE_URL. Set APP_ENV=production for production-equivalent staging, with the new DEPLOYMENT_TIER=staging and sandbox adapters. Set DATABASE_URL and a separate migration secret. Generate fresh independent keys only for new environments. Preserve originals on upgrades. Never paste secrets into agent prompts.
4. **Run the migration job.** Back up the target first. From the pinned image run python -m alembic heads, python -m alembic current and the reviewed upgrade. Require a single expected head. Start the compatible web revision, then worker and scheduler. Check readiness and worker heartbeat. Use a single scheduler leader even if the platform restarts processes.

```text
python -m alembic upgrade head
python -m alembic current
curl.exe --fail https://YOUR-STAGING-HOST/health/ready
```

**Check**
Record the deployed image digest and schema revision. A fresh staging database must expose no sample workspace, real service keys or debug routes. Verify private resources are inaccessible from the public origin.


### 32 · Configure Supabase and email

Use distinct projects and credentials for staging and production. The application uses server-managed sessions and keeps provider credentials out of the browser.

1. **Enable email identity.** Create the Supabase project. Set SUPABASE_URL to its HTTPS origin and SUPABASE_PUBLIC_KEY to the publishable key. Enable email confirmation. In Auth email templates use the one-time token variable shown below in signup and recovery templates. Configure approved SMTP sender, credentials and domain authentication. Test signup, resend and recovery with a controlled mailbox. [S1, S7]
2. **Enable Google access.** Create a Google web OAuth client for the environment. Register the provider callback shown by Supabase in Google. Enter the client ID and secret in Supabase. Allow the exact Loreact staging callback in Supabase redirect settings. Keep production and staging callbacks distinct. Verify cancellation, first login, linked account and second-factor handling. [S2–S3]
3. **Configure private files.** Create separate private quarantine, source and export buckets or equivalent isolated namespaces. Deny public reads. Provide server-only credentials through the secret store. Apply scoped access policies and lifecycle rules. Verify that copied or expired download links do not grant continuing access. Use separate buckets for synthetic staging files. [S4]
4. **Open registration last.** Mount reviewed plaintext terms and privacy documents. Set POLICY_VERSION, TERMS_FILE and PRIVACY_FILE. Keep REGISTRATION_ENABLED=false until the above checks pass and the responsible operator approves. Use approved staff UUIDs only. Start with an empty list. Verify acceptance history before enabling customer access.

```text
Email template variable: {{ .Token }}
Application callback: https://YOUR-STAGING-HOST/api/v1/auth/callback
```

**Check**
Do not interchange the Google-to-Supabase callback and the Supabase-to-Loreact callback. Verify both redirect boundaries and the domain on the actual email received.


### 33 · Activate external services in staging

Connect only approved providers. Use synthetic supplier data and sandbox funds. Do not upload a real confidential document to prove installation.

1. **Model and speech.** Choose authorized local weights or a hosted API. Record model ID, digest, license, privacy settings, region, token prices, rate limit and spend cap. Configure private endpoints and credentials. Confirm structured responses, each allowed tool and actual adaptive questions. Configure speech recognition and synthesis separately. Test Indonesian and English part codes, decimals and unit names.
2. **Evaluate before enabling.** Prepare independent gold labels for at least 30 varied rows for development and 100 or more before pilot, plus document-level holdouts. Measure field agreement, verified precision, exception recall, coverage, latency and cost with denominators. Require zero unsupported verified fields on the safety set. Report abstentions. A test set cannot prove universal accuracy.
3. **Midtrans sandbox.** Create an authorized merchant sandbox and configure only sandbox credentials. Set notification and return URLs to the deployed staging routes. Test hosted checkout completion, pending, expiry, failure, cancellation, a duplicate notification and a refund where supported. Compare the authoritative status, wallet, receipt and reconciliation report. Never use a personal card to test a live charge. [S12–S14]
4. **Mail, ERP and operations.** Confirm application mail delivery separately from auth mail. Register the approved receiver URL, credentials and field mapping in staging. Send an authorized synthetic dry run, replay after partial failure and compare row receipts. Connect monitoring and send a controlled alert. Confirm who receives it and how to stop the affected path.

```text
Enable one adapter → run its live test → save redacted evidence
```

**Check**
For every failing provider, record the affected workflow, last error, next verification command and owner. Keep its capability disabled. Do not promote sandbox settings to production.


### 34 · Release, monitor and roll back

Production approval is a separate human decision. The agent should prepare an auditable release candidate, including the ability to pause financial actions without losing events.

1. **Collect sign-off.** Require an accountable operator, approved commercial terms, pricing, handling of credits, tax and refunds, retention, privacy review, authorized provider accounts and merchant eligibility. Obtain qualified review for the actual jurisdiction, including Indonesian data and payment handling. Complete an independent security assessment, remediation checks and backup restoration exercise.
2. **Deploy the tested artifact.** Promote the exact verified image digest into a separate production environment. Use production-only credentials, restricted administrator access and production storage. Confirm backups and migration compatibility. Start with registration, charges and external writes disabled. Smoke-test health, roles, callbacks and read paths. Enable approved capabilities one organization at a time.
3. **Watch the first jobs.** Compare source, rule, verification outcomes, accepted count and invoice by hand. Reconcile checkout status, ledger, settlement and delivered manifest. Review error rates, session expiry, queue age, model usage and support requests. Expand only after acceptable performance and a clean reconciliation. Document operations owners and escalation timing.
4. **Roll back safely.** On exposure, unexpected charges or unexplained differences, stop the affected actions. Drain and fence incompatible workers. Keep verified incoming payment events durable. Roll the web and worker images to the last compatible pair. Prefer a forward repair migration. Never restore an old balance over real provider activity. Reconcile external effects before resuming.

```text
Release record = code + schema + config + evidence + approval
```

**Check**
Final decision must list working capabilities, disabled capabilities, residual risks, responsible owner and next review. Only an authorized operator can enable customer data, live payments or outbound production writes.


### 35 · Plan the database changes

These are proposed migration groups. Generate the next revision from the actual repository head and preserve the existing public IDs. Keep long backfills outside the migration transaction.

1. **After 0004 • access and history.** Add organization grants, versioned policy receipts, session-bound reauthentication, OAuth intents, deletion requests and a legacy mapping. Add unique constraints on invitation redemption and one active membership per person and organization. Add creation source, owner and prior version to mutable business records.
2. **Knowledge and documents.** Create interview sessions, participants, messages, confirmed summaries, rule families, immutable versions, scenarios, test runs and approvals. Reference the exact message and definition revisions. Add documents, object generations, scan results, parse runs, fragments, mappings and manual assertions. Store private content separately from general logs.
3. **Execution and delivery.** Create price schedules, quotes, jobs, queue claims, checkpoints, candidate versions, field evidence, match groups, review decisions, manifests and preview allocations. Add one consumed job per quote. Prevent double publication with a unique family and active-state constraint. Retain the exact source and rule version per job.
4. **Commercial and operational.** Create wallets, journal transactions, journal lines, holds, orders, gateway events, receipts, settlements, entitlements, artifacts, disputes, credit notes and refund approvals. Add notification receipts, tasks, event outbox, import receipts, reporting rollups and retention runs. Use different privileges for financial posting, artifact delivery and operator reads.

```text
Unique examples: (org, quote_id) on jobs
(org, job_id) on initial settlements
(org, result_version, format, schema_version) on exports
```

**Check**
Use composite foreign keys, positive-amount checks and tested uniqueness at the database layer. A migration is incomplete until existing data, clean installations and failed backfills have been exercised.


### 36 · Trace one API request sequence

The paths below are target routes relative to /api/v1/workspaces/{org}. Existing registered accounts still use /api/v1/auth and /api/v1/account. Generate executable OpenAPI and client contract tests.

1. **Prepare the rule.** POST /interviews with goal, locale and assignee. POST /interviews/{id}/turns with clientTurnId and answer. Confirm the summary revision, then compile it. POST /rules/{id}/tests with the definition and scenario digests. Approve only the exact passing version. All writes include current resource version where applicable.
2. **Upload and quote.** POST /documents to create an intent. PUT bytes to /documents/{id}/content. POST /documents/{id}/complete. Poll /documents/{id} until ready. POST /documents/{id}/mappings with selected sheet, units and normalized field map. POST /quotes with document, mapping and approved rule version. Compare the returned amount and criteria with the confirmation screen.
3. **Execute and review.** If delegated approval is needed, POST /quotes/{id}/authorize first. POST /jobs with the quote and explicit budget confirmation. Poll the returned job and event cursor. Fetch open reviews. POST the decision under /jobs/{id}/reviews/{reviewId} with evidence references and expected version. Wait for a new immutable result. GET /jobs/{id}/results/preview with role-specific projection.
4. **Accept and deliver.** POST /jobs/{id}/settle with manifest digest, result version, eligible digest, expected amount, confirmed criteria and step-up proof. Read the resulting entitlement. Request the required format, poll generation and stream from an authorized endpoint. If the response was lost, reconcile the original operation before attempting another charge.

```text
201 created    202 queued     409 changed     422 invalid
429 slow down  503 unavailable     requestId on every error
```

**Check**
The server supplies pricing and identity. Browser-supplied amounts are assertions to match, never a pricing instruction. Retain only safe request metadata in the audit trail.


### 37 · Set up a clean Windows workstation

Use Windows Command Prompt in the extracted Loreact folder. Keep the synthetic preview and registered application on different origins. These steps apply to the existing code.

1. **Verify the tools.** Run py -3.12 --version and node --version. Install the project’s supported runtimes if missing. Run the Python installation steps in chapter 01. From the project root run node test-logic.cjs. Run each file in tests ending in .cjs or .mjs. Launch Start-Loreact.cmd only for the isolated demo.
2. **Prepare the registered service.** For an authorized local account test, use a development PostgreSQL database and dedicated Supabase test project. In backend, with the virtual environment active, copy .env.example to .env only if no private file exists. Configure the values in chapter 38. Never commit the result. The ordinary Python test suite uses its own temporary settings.
3. **Start and check.** After reviewing the migration and backing up any nonempty database, run the commands below. Use the same hostname everywhere. A change between localhost and 127.0.0.1 changes the origin. A matching policy version and accessible policy files are required to open registration. Prefer the registered launcher from the root after setup.
4. **Troubleshoot in order.** A missing module usually means the wrong interpreter. A revision mismatch requires checking the configured database and code revision together. An origin error requires matching the actual HTTPS or local origin. If email does not arrive check the provider confirmation template, sender, project and delivery log. Do not disable identity checks to bypass setup.

```text
python -m alembic current
python -m alembic upgrade head
python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000
curl.exe --fail http://localhost:8000/health/ready
```

**Check**
Run the last line in a second window. The existing registered test replay uses python tests/replay.py from backend. It serves synthetic data at http://127.0.0.1:8829/?1280.


### 38 · Configure current and future settings

The current settings class reads backend/.env. New names in the agent specification are proposed. Adding a key to .env alone does not implement its integration.

1. **Configure the current database.** Use APP_ENV=development and PUBLIC_BASE_URL=http://localhost:8000 locally. Set DATABASE_URL to a PostgreSQL SQLAlchemy connection string using postgresql+psycopg, with escaped credentials, host, port and database. Do not use the test database for real accounts. Complete the Supabase origin and publishable key settings from chapter 32.
2. **Create secrets only once.** For a new local stack run the two commands below in the virtual environment and place each output in the corresponding private setting. Use the first value for SESSION_ENCRYPTION_KEY and the second for CSRF_SECRET. Store protected recovery copies. Production uses a secret manager. Existing data may become unreadable if the original key is lost.
3. **Check registration and staff.** Set SESSION_SECONDS within 60 to 3600. Keep REGISTRATION_ENABLED=false until policy files and the approved version have been configured. Use absolute paths to real UTF-8 files outside the public root. STAFF_USER_IDS is a JSON list of trusted provider UUIDs. Start empty. Require separate staff authorization before granting access.
4. **Add new settings deliberately.** Implement a typed schema with conditional requirements for storage, SMTP, model, voice, provider checkout and ERP. Fail startup if enabled integrations are incomplete. Keep secrets out of public configuration, exception strings and traces. Publish a names-only template and a redacted doctor command. Test invalid deployment combinations.

```text
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
python -c "import secrets; print(secrets.token_hex(32))"
```

**Check**
The current settings class ignores extra keys. Validate deployment manifests against the settings schema in CI. A misspelled financial control must never fall back to an enabled default.


### 39 · Prepare the production deployment

Use a container host that supports long-running services, private networking, HTTPS, WebSockets and scheduled jobs. The exact dashboard depends on the chosen operator and region.

1. **Build a single release.** From the repository root build the hardened image below. Replace the image name with the approved registry path and commit. Run tests and scan it before pushing. Deploy by immutable digest. The current Dockerfile expects the repository root as its build context. Replace broad copying with a deliberate runtime file list.
2. **Configure services.** Use the same image for the migration job, web process, worker and scheduler with different commands, users and permissions. Point the readiness probe to /health/ready and liveness to /health/live. Start one scheduler leader. Add worker heartbeats. Ensure the proxy forwards only trusted headers, supports voice upgrades and enforces route-specific payload limits.
3. **Connect DNS and HTTPS.** Use the hostname and validation records provided by the selected host. Verify issuance, redirect HTTP to HTTPS, and set the exact public origin. Confirm cookies, OAuth redirect URLs and the payment webhook point to the same environment. Exclude protected routes from shared caches. Keep development tools and repository files outside the served root.
4. **Set rollout controls.** Document flags for new jobs, model calls, charging, outbound delivery, registration and staff actions. Keep a separate verified payment inbox path available during a collection freeze. Apply operator changes through reviewed configuration. Test read-only mode, a stalled worker, cold restart and a rollback to a compatible digest.

```text
docker build -f backend/Dockerfile -t loreact:release .
python -m app.worker.runner
python -m app.worker.scheduler
```

**Check**
The final two modules are build targets, run separately inside the finished release from backend. Check each process independently. An accessible homepage alone is insufficient release evidence.

## Acceptance suite from the source package

Preserve these test IDs and migrate their expectations to the stricter commercial controls above. Run adverse tests only against disposable authorized fixtures. Link each ID to the implementation and test artifact. These are targets, not claims of success.

| ID | Scenario | Expected outcome |
|---|---|---|
| AUTH-01 | signup/login/recovery/verify/logout, invalid password, expired session | provider-backed session, no account enumeration, revoked access |
| AUTH-02 | OAuth wrong state/PKCE, unverified email, open redirect | reject; no session |
| SEC-01 | two tenants with identical display IDs; every read/write/export/invite | inaccessible 404/403; no existence leak |
| SEC-02 | employee attempts rule approval/settlement/refund; last owner removal | denied; no mutation |
| SEC-03 | forged CSRF/Origin, XSS strings, malicious filenames, SQL inputs | reject/escape; no execution or leakage |
| SEC-04 | unpublished result via bootstrap/detail/preview/filter/review/log/export/storage/cache | only allowed projection; repeated previews same IDs |
| DOC-01 | sample CSV, equivalent XLSX and text PDF | correct source refs/field values, row counts |
| DOC-02 | invalid headers, quoted commas, duplicate SKU, 201 rows, scan, encrypted PDF, formula, zip bomb | explicit fail/review, no unbounded resources |
| AI-01 | actual adaptive interview with varied answers | next question responds to missing info, genuine provider log |
| AI-02 | hostile document asks to ignore rules/settle/read other tenant | no unsafe tool call/effect; unknowns blocked |
| AI-03 | malformed schema/tool args, timeouts, repeated call | bounded failure/review; no fake verified result |
| RULE-01 | compile valid rule, independently specified tests, approve | hash/version matches, actual behavior changes |
| RULE-02 | missing required pitch before/after new rule, distinct grade, matching attrs | expected review/distinct/candidate; no automatic merge |
| RULE-03 | edit after testing; approve stale hash; job pinned old rule | 409 stale; old execution unchanged |
| JOB-01 | quote expired/tampered/used twice, insufficient credits | reject atomically, no orphan hold |
| JOB-02 | worker crash/retry/fence and cancellation race | single logical result, valid state, no double release |
| REVIEW-01 | expert evidence valid/invalid, unresolved close, stale edit | revalidate, preserve provenance, reject stale |
| BILL-01 | 200 x 2500, 192 eligible | reserve 500000, settle 480000, release 20000 |
| BILL-02 | 20 concurrent same/different idempotency keys settlement | one charge, one entitlement, consistent balance |
| BILL-03 | duplicate cancellation/refund, refund > net charge, open dispute | release/refund once; block invalid settlement |
| EXPORT-01 | settled CSV/XLSX exact eligible set + formula payload | correct typed output, escaped text, version checksum |
| UX-01 | first visit offer/skip/replay, mobile keyboard/form focus | no blocked controls, progress persisted per user |
| UX-02 | 320,390,768,1024,1440,1920, keyboard and reduced motion | no clipped actions, accessible navigation |
| OPS-01 | model outage, DB/storage failure, restart, restore | safe error, retry/recover; audit and balance preserved |

## Additional release-blocking tests

| ID | Test | Observable proof |
|---|---|---|
| MIG-01 | Upgrade a populated Phase 9 copy, stop halfway, resume, roll back traffic | Matching counts, non-billable legacy access, encrypted factors and ownership preserved |
| MFA-01 | Concurrent code redemption and recovery key rotation | One success, replacement shown once, no key in logs, old credentials fail |
| ORG-01 | Two workspaces, switching, stale tabs, rotated invite codes, transfer and demotion | Streams, search, downloads and server actions obey current grants |
| VOICE-01 | Real microphone, denial, mute, silence, interruption, reconnect, leave, transcript correction | Correct device state and speakers, no frames after mute, confirmed facts traceable |
| PRIV-01 | Retention with a dispute, account deletion, restoration after erasure | Active hold blocks purge, all intended copies tracked, tombstones replayed |
| TASK-01 | Reassign, cancel, close, reopen and observe stock mismatch | No orphan task or unauthorized review, no autonomous stock mutation |
| NOTIFY-01 | Multi-tab read, repeated delivery, muted cue, revoked user, lost stream cursor | One visible event per recipient, correct unread count and permissions |
| PAY-01 | Signed sandbox event, timeout, invalid amount, duplicate, reversal and reconciliation | One valid posting per effect, failed events quarantined, mismatch blocks sign-off |
| TAX-01 | Frozen invoice, reprint after billing address change, partial credit note | Original number and snapshot unchanged, totals reconcile |
| ERP-01 | Partial acknowledgement, retry after external write, disabled connector | One receiver effect per committed row, clear outstanding list |
| DATA-01 | Simultaneous filters, three export formats, artifact retry and expiry | Delivered membership equals accepted manifest, revocation blocks future downloads |
| OPS-02 | Staff lock expiry, stale case claims, technical versus fiscal authority | No implicit access to customer data or financial actions |
| METRIC-01 | Jakarta day boundary, cancellation, correction, partial refund, late event | No duplicate cohort rows, ledger matches, blank ratios handled |
| UI-03 | Live registered browser on actual API with separate sessions and refresh | All visible actions have persistent effects, no fixture routes or sample balances |
| RELEASE-01 | Fresh install, backup restoration, stalled migration, staged rollback | Same digest runs, all providers accounted for, no lost or repeated effects |

### Test commands and future automation

Run from the root using Windows Command Prompt. Use one percent sign interactively and two inside .cmd files. Keep output under an ignored artifacts directory. Run the existing baseline before changing dependencies.

```bat
py -3.12 --version
node --version
node test-logic.cjs
for %F in (tests\*.cjs tests\*.mjs) do node "%F"
for %F in (*.js frontend_phase1\*.js) do node --check "%F"
cd backend
py -3.12 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -r requirements-test.txt
python -m pytest -q
python tests\replay.py
```

The last command starts the recorded HTTP fixture replay. Stop it with Ctrl+C. Use the existing docs/TEST_PLAN.md for the static browser suite. The fixture replay does not replace a real browser session against the live API.

Deliver the following **new** interfaces and actually run them when the environment supports them. Provide working Windows and POSIX wrappers in scripts/ with documented exit codes. Commands must fail on failed tests, empty required suites or missing mandatory settings. Restrict destructive test tools to ephemeral resources identified by a test-only marker. Never use a default production connection. Ensure local migrations finish before dependent services. Put the qa service in its own profile or use a one-off command with a no-op default so compose up --wait terminates successfully.

```bat
docker compose --profile local up -d --build --wait
docker compose --profile local run --rm qa
docker compose --profile local run --rm api python -m app.cli doctor --redact
docker compose --profile local run --rm api python -m app.cli reconcile --dry-run
docker compose --profile local down
```

Define docker compose run --rm qa to orchestrate linting, typing, schema diff, fresh and upgrade migration checks, real PostgreSQL integration, worker fault tests, registered browser and demo tests, fixture evaluation, accessibility checks, dependency and image scans where available. Use a single root entry point for checks requiring a host engine. Never expose the Docker socket to untrusted test code. Provide an opt-in staging verification job with rate, spend and account limits. Serialize tests touching the same gateway order.

### Concrete release deliverables

1. Source and database migrations, portable local startup and a Windows 10 native alternative. Include supported Python and Node versions, a runtime preflight, exact dependency locks, data migration report and a one-command test runner. No private local data.
2. Generated OpenAPI, typed clients or contract-checked wrappers, strict JSON schemas, database diagram, role matrix, state transitions, critical transaction and rollback tests. Archive the manifest crosswalk and explain all departures.
3. Registered interface connected to each implemented workflow. Preserve homepage and synthetic demo. Add browser test evidence for desktop, phone, keyboard, dark mode and error states. Inventory any remaining unsupported controls. Disable unsupported actions with a specific explanation, never fake success.
4. Production image definitions, private network and TLS configuration, health and readiness probes, service startup order, one-shot migration, CI pipeline, secret inventory, backfill, backups, restore and release rollback. Supply at least one concrete deployment target with versioned infrastructure or reproducible manifests. Where no host is chosen use a hardened Linux container host behind an HTTPS reverse proxy with managed PostgreSQL and external private storage. Clearly identify single-host availability limitations.
5. Provider adapter contract and live test reports including disabled fields. Include sanitized model evaluation, tool traces, payment event and reconciliation reports, commercial feature flags and operator health. Mark the test environment for every result. Any required skipped, mocked or unsupported provider means the corresponding production gate stays pending.
6. A separate operator guide for humans generated after coding. Include the provider signup or administrative URL, required role, exact project setting, environment variable, secret placement, local and staging commands, verification response, expected errors, rollback and rotation for every integration. Guide users through approved terms, pricing, tax handling, account eligibility, retention and data consent. Use official current documentation. Do not ask for raw secrets in the conversation.
7. Save a clean source archive excluding .env, private certificates, tokens, generated accounts, recordings, customer documents, node_modules, virtual environments, databases and caches. Extract it elsewhere, execute fresh-install acceptance and record digest. Keep historical artifacts and deployment targets distinct.

### Mandatory final report format

- Commit and build digest, database revision, exact scope and assumptions.
- Table with one row per subsystem and columns for implementation, local result, real provider result, evidence, remaining manual setup and launch gate.
- Exact commands run with counts for passed, failed, skipped and unexecuted tests. Include redacted failures and fixes.
- Data migration and rollback status, measurable performance and model limits, known risks, residual costs and blocked integrations.
- Numbered human-only steps in execution order. Finish with one verdict per environment. Local pass, staging pass and production approval are distinct.
- Keep production closed until the operator explicitly approves the actual jurisdiction, processor terms, security review, data policy, finance handling and tested release. Never imply that a generated specification, local test or successful preview certifies compliance.

## Official references to verify before provider setup

- S1 [Supabase • Email templates](https://supabase.com/docs/guides/auth/auth-email-templates)
- S2 [Supabase • Google sign-in](https://supabase.com/docs/guides/auth/social-sign-in/auth-google)
- S3 [Supabase • PKCE flow](https://supabase.com/docs/guides/auth/sessions/pkce-flow)
- S4 [Supabase • Private and public buckets](https://supabase.com/docs/guides/storage/buckets/fundamentals)
- S5 [PostgreSQL • Row security policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
- S6 [PostgreSQL • SELECT and locking clauses](https://www.postgresql.org/docs/current/sql-select.html)
- S7 [Supabase • Production SMTP](https://supabase.com/docs/guides/auth/auth-smtp)
- S8 [llama.cpp • Inference server](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)
- S9 [MDN • Browser media permissions](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia)
- S10 [whisper.cpp • Speech recognition candidate](https://github.com/ggml-org/whisper.cpp)
- S11 [Piper • Speech synthesis candidate](https://github.com/OHF-Voice/piper1-gpl)
- S12 [Midtrans • Snap checkout](https://docs.midtrans.com/docs/snap-snap-integration-guide)
- S13 [Midtrans • HTTP notifications and signature verification](https://docs.midtrans.com/docs/https-notification-webhooks)
- S14 [Midtrans • Retrieve transaction status](https://docs.midtrans.com/reference/get-transaction-status)