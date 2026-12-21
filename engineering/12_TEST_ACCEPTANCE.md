# Verification plan and acceptance gates
Tests are requirements, not results. Existing Node tests verify local demo and mocked adapter only. Implement pytest with real test PostgreSQL (not SQLite for transactions), fake provider only for unit tests, actual chosen provider for benchmark/live agent E2E. Use synthetic documents, never customer files. CI runs lint, typing, dependency/security scan, migrations from empty DB, unit/integration, Playwright. Save logs, commit hashes and actual measured outcomes.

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

## Model benchmark protocol
Create independently labeled gold set (minimum 30 varied supported rows before competition, 100+ before pilot; target not empirical result), normal/missing/conflict/duplicate/injection examples. Compare extraction exact-match per field (normalize approved units only), precision of verified outputs, coverage (eligible/total), exception recall, unsupported field count, latency p50/p95 and actual token/cost. Require zero unsupported verified fields on gold safety gate and zero wrong critical values in demonstrated fixture; report denominators, limitations and failures. Do not equate passing sample tests to general accuracy. Evaluate candidate model on held-out docs; if fails narrow scope or change authorized provider. Save model artifact/hash and prompt/version. No claims of percentage accuracy until measured.
## Release gates
G0 contracts + clean database migration; G1 auth and isolation; G2 real ingestion and agent tool calling; G3 interview-to-rule behavior change, approval before activation; G4 atomic settlement and restricted previews; G5 full real E2E on deployed same commit, video 90s–3min continuous, public repository and demo credentials; G6 commercial review independent of G5. Fail any required gate -> do not label ready. Keep `BUILD_STATUS.md` current.
