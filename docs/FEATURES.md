# Loreact product framework: feature inventory

## Scope and terminology
Loreact is an expert-guided technical supplier-data processing service for manufacturers and industrial component distributors. The initial production slice handles supported non-safety-critical component records. Fasteners are the illustrative dataset, not a restriction on the target industry. Results must be checked against source evidence and approved, versioned business rules; unsupported cases remain unresolved. Verified means the configured checks passed, not an independent certification of physical or supplier accuracy. Accepted means an authorized customer approved an immutable result version and its charge. Delivered means a settled export was made available.

Status key: **Demo** = actually interactive browser-local behavior, synthetic data only. **API surface** = UI/client endpoint or contract exists, real implementation remains the backend team's task. **Later** = design requirement/backlog, not a shipped control. The local demonstration is not a secure service.

| Area | Feature / user action | Status |
|---|---|---|
| Public site | Existing homepage, pricing example, FAQ, light/dark mode, login links | Demo |
| Identity | Email/password form, sample credentials, visible Google OAuth preview | Demo |
| Identity | Email/password registration and login, Google OAuth start, email verification and password recovery screens | API surface |
| Identity | Secure session establishment, password hashing, email links, OAuth callback/PKCE/state, logout and revocation | API surface, backend required |
| Identity | Session expiry, account deletion, MFA, security notifications, enterprise SSO | Later |
| Legal | Terms and privacy preview pages, acknowledgement, workspace setup agreement | Demo |
| Legal | Versioned acceptance, DPA, controller/processor identities, retention policies, lawful international transfers | API surface / legal review |
| Onboarding | Replayable 11-action contextual tour, automatic page navigation, animated target highlight, one instruction at a time, pause/resume, skip and back | Demo |
| Onboarding | New signup opens guide; sample workspace, sample credits, sample CSV | Demo |
| Workspace | Company name and industry, workspace creation/configuration | Demo / API surface |
| Workspace | Sample member management; real invitation endpoint, authorization on every request | Demo / API surface |
| Workspace | Multiple organizations, pending invitation management, SSO/SCIM, owner transfer | Later |
| Overview | Active jobs, verified count, unresolved count, available credits, review/approval list, audit activity | Demo |
| Jobs | Create job, choose supplier, immutable rule snapshot, source file, fee, quote, maximum budget authorization | Demo |
| Jobs | Actual CSV parsing (max 200 rows, 1 MB), included example, malformed CSV/duplicate source SKU validation | Demo |
| Jobs | PDF/XLSX upload, server quote and document retention | API surface |
| Jobs | Job list search, status filter, detail tabs, cancellation and reservation release | Demo |
| Jobs | Queue, progress, processing, failed states, retry and refresh | API surface |
| Sources | Source filename, row references, raw source attributes, source/evidence inspector | Demo |
| Sources | Private original file storage, file-type sniffing, scan, document hash, precise page/cell spans | API surface |
| Sources | Secure in-app PDF/Excel viewer, OCR/engineering drawings, direct ERP integrations | Later |
| AI interview | Create interview, predefined question flow, transcript, completion and manual rule draft | Demo |
| AI interview | Adaptive next question, structured knowledge/checklist, compilation endpoint | API surface |
| Knowledge | Rule requirements schema, source transcript, structured JSON, draft/test/approve/retire | Demo |
| Knowledge | Rule revision, prior version retained for existing jobs, export JSON | Demo |
| Knowledge | General constrained DSL, semantic comparison, expert-authored expected tests, approval policy | API surface (demo limited to required-field checks) |
| Validation | Built-in and custom scenarios, expected/actual, failure blocks draft activation | Demo |
| Validation | Regression suites across rule versions, evidence-grounded extraction accuracy benchmarks, model/version evaluation | API surface / Later |
| Processing | Material alias normalization, numeric checks, category from CSV/context, package unit cost, exact identity match candidates | Demo |
| Processing | LLM extraction/categorization, adaptive plan, tool execution, independent validation, fuzzy candidate retrieval | API surface |
| Processing | Actual tool-call log, timing, failures, retries, cancellation and progress | API surface; local logs clearly deterministic |
| Review | Missing/invalid technical fields, confirmed source evidence, revalidation | Demo |
| Review | Potential matching component, human keep distinct or exclude confirmed duplicate, no automatic merge | Demo |
| Review | Separate correction vs durable rule proposal, expert role approval, conflicting source evidence | Demo / API surface |
| Review | Assign/reassign, notify, SLA, request source from supplier, bulk review | Later |
| Results | Submitted, verified, unresolved, excluded counts; fixed sample; evidence; proposed charge | Demo |
| Results | Restricted preview, acceptance confirmation, server-authorized paid export | Demo UI / API surface (browser storage is not a security boundary) |
| Results | Actual CSV download, spreadsheet formula injection protection, accepted-only records | Demo |
| Results | Server XLSX export, field-level evidence links, signed expiring download, ERP mapping | API surface / Later |
| Billing | Synthetic deposit, available/reserved credits, transaction history, cancellation release | Demo |
| Billing | Settlement exactly once in local flow; dispute opens hold; correction/refund demo | Demo |
| Billing | Immutable ledger, transactional reservations, idempotent settlement, version checks, permissions | API surface |
| Billing | Real provider, payment webhooks/signature verification, reconciliation, tax invoice, credit limits | Later |
| Audit | Activity history and JSON export | Demo |
| Audit | Server audit trail with actor, tenant, resource version, timestamp, correlation ID, redacted payload | API surface |
| Support | Search pages/jobs/rules, help dialog, replay guide, theme preference, reset demo | Demo |
| Support | Account recovery pages and error states, backend unavailable screen | Demo / API surface |
| Support | Incident support tickets, email/in-app notifications, status page | Later |
| Accessibility | Keyboard navigation, native dialogs/details, focus indication, reduced motion, responsive tables | Demo (formal accessibility audit pending) |
| Operations | Secure configuration, server health checks, backup/restore, monitoring, quota controls | Later / backend launch gate |

## User journeys and acceptance conditions
1. Visitor opens public site, selects Try demo, arrives at login/signup. A new signup launches guided setup. Demo login uses synthetic credentials only; recovery and Google screens disclose no live connection.
2. Administrator sets company and reviews policies, then learns credit model. User may skip/replay guide without losing work. Production records agreement version, identity, time and workspace.
3. Expert starts an interview, supplies source-grounded decision procedure, reviews knowledge summary, compiles rule draft. In the demo this is guided and manually configured. Production uses actual adaptive questioning and model output validation.
4. Expert creates representative tests and expected results, runs the rule interpreter, examines failures, and approves a passing version. New jobs can use the active version; running jobs retain their pinned version. Revisions are separate versions, old versions remain auditable.
5. Employee creates job, uploads supported file, chooses rule and obtains quote. User approves budget. Server must atomically reserve maximum charge and create queued job; failure must not leave orphaned reservation. Sample data is usable without a separate upload.
6. Worker validates file, extracts raw fields and references, normalizes supported units, categorizes, calculates costs, identifies matching candidates, executes approved rules, stores structured draft and tool log. It may call only allowlisted tools; no arbitrary generated code.
7. For missing, conflicting or ambiguous data, the agent pauses that record. Expert supplies evidence or marks a record unresolved. Exact matching attributes are a candidate, never proof of identity. Confirm distinct supplier listing or exclude duplicate with reason. New general rules must be drafted/tested/approved separately.
8. Customer reviews fixed sample plus summary and evidence, requests correction if criteria fail, or accepts eligible results. Unresolved/excluded rows are not charged. Disputes suspend settlement; partial eligibility is explicitly shown.
9. Backend atomically settles authorized eligible result version and releases unused reservation. Full accepted export becomes accessible only after settlement. A correction/refund policy handles defects after delivery; downloaded data cannot be recalled.
10. Admin exports owned rules and audit history, manages authorized members and retention. Logout ends session. Support, recovery, errors, timeouts, retry and deletion require real service endpoints before launch.

## Role matrix (proposed production policy)
| Action | Employee | Expert | Finance reviewer | Administrator |
|---|---|---|---|---|
| View authorized jobs and summaries | Yes | Yes | Yes | Yes |
| Submit/cancel permitted jobs | Yes | No | No | Yes |
| Start/answer interviews | No | Yes | No | Yes |
| Draft and test rules | No | Yes | No | Yes |
| Activate/retire rules | No | Yes (authorized) | No | Yes (authorized) |
| Resolve technical exceptions | No | Yes | No | Yes (authorized) |
| Review restricted sample | Yes | Yes | Yes | Yes |
| Accept and settle | No | No | Yes | Yes |
| Open disputes | Yes | Yes | Yes | Yes |
| Approve refunds | No | No | Yes (policy) | Yes (policy) |
| Export settled results | Authorized | Authorized | Authorized | Authorized |
| Invite/remove members, settings | No | No | No | Yes |
| Export audit and rules | Policy | Rule export | Finance audit | Yes |

Authorization is server-side and resource/tenant-scoped. UI visibility is only convenience. Demo administrator is not an authenticated role. For real financial actions use separation of duties and approval thresholds where appropriate.

## Excluded from the initial implementation
Physical inventory counting, autonomous machinery, safety-critical engineering decisions, arbitrary workflow code, unrestricted external browsing, generic chatbot, arbitrary document layouts, scanned drawing interpretation, cross-company learning, guaranteed savings, guaranteed factual correctness. Do not imply these are shipped or required for the competition.
