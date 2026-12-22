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

# Phase 7 checks

Run node tests/analytics.test.cjs, backend pytest and the isolated browser flow. Verify day boundaries, rule groups, export, staff eligibility and expiry, independent claim, stale assignment, version conflict, privacy filtering and resolution. Validate the hosted provider and deployment separately as described in PHASE7.md.

# Phase 6

Run the backend suite from backend with `python -m pytest -q`. Follow [the registered workflow](PHASE6.md) in two separate browser profiles. Verify tenant separation, email-bound invitations, throttling, revocation, stale commands, owner succession, personal session controls and deletion holds. Repeat on staging with actual email, PostgreSQL and simultaneous requests.

## Previous phases

> Phase 2 update · [Document import](DOCUMENT_IMPORT.md) supersedes older upload, mapping, pricing and processing guidance below.

# QA and release gates

## Executed frontend framework tests
- Node syntax checks for JavaScript files.
- `node test-logic.cjs`: local CSV parser, reservation accounting, sample access projection, blocked pre-settlement export, required evidence, matching review, dispute hold, settlement, duplicate-charge prevention, refund, rule testing/approval/revision, interview completion, member changes, persistence/reset.
- `node tests/api-client.test.cjs`: mocked HTTP transport, bounded snapshot, quote/submit payloads, CSRF/idempotency headers, API error handling. Not a real server integration test.
- `python tests/browser_check.py`: Chromium embedded HTML with local assets, six widths × ten dashboard views, key end-to-end local interactions, download, onboarding, themes, homepage CTA targets and animated FAQ. This is not a cross-browser or live-deployment test; normal URL navigation was blocked by the test environment.
- Static relative-link and asset checks. Responsive checks permit horizontally scrolling data tables.

## Additional acceptance tests for the backend team
| Area | Required test |
|---|---|
| Identity | Valid/invalid signup/login, recovery and verification links, OAuth cancellation/callback, session expiry and revocation, no credential logging |
| Membership | Invite acceptance, unauthorized role changes, cross-tenant IDs, owner removal, permission checks for every endpoint |
| Uploads | PDF/XLSX/CSV MIME and signature, oversized files, malicious documents, malformed/unsupported layout, duplicate records, timeout |
| Interviews | Different expert answers lead to relevant follow-ups and a different validated rule; missing knowledge is identified |
| Rules | Invalid schemas, unsupported operators, custom expected tests, version changes, stale approvals, pinning old version for running jobs |
| Agent | Actual model-generated tool requests, argument validation, tool results, unsupported instruction rejection, timeout/retry, finite step limit |
| Evidence | Field-by-field source matching, conflicting/missing fields, false duplicate candidates, human correction, no guessed values |
| Quotes | Tampering, expiry, altered file/rule, insufficient balance, cancellation and double-submit |
| Results | Fixed sample, role-scoped exceptions, no hidden records in network responses/logs/storage, no unauthorized export, version consistency |
| Settlement | Concurrent requests, replay, stale acceptance, insufficient reservation, atomic ledger/access grant, unused credit release |
| Disputes | Pre-settlement hold, approved correction, refund cap, immutable audit, post-delivery correction and changed version |
| Operations | API outage, worker crash and resume, stale session, retry after uncertain outcome, backup restoration, quota/cost limits |
| UX | Full browser navigation, all dialogs and empty states, mobile/desktop/tablet, keyboard-only, screen reader, 200% zoom, reduced motion |

No real user data, money, or confidential documents before these gates and legal/security review. No guarantee of absence of bugs or regulatory compliance. Test with synthetic fixtures and independently labeled examples. Establish the competition-ready subset first, then expand production capacity.

- `python tests/tour_check.py`: focused 11-step onboarding walkthrough, CSV export, pause/resume, replay, back, return-to-step, dark mode and target/card positioning at 320, 390, 768, 1024 and 1440 px. Passed in embedded Chromium. Full legacy browser regression timed out in the prior run; live backend, physical devices and other browsers remain unverified.

## Phase 3

Run `node tests/work.test.cjs` and the existing suites. Run `py -3 preview.py --test` in a clean browser profile with synthetic data. Look for PASS. Test 320, 390, 768, 1024 and 1440 pixel widths and both themes. Confirm a second account sees its own assignments and cannot open Team. Check due, completed and reopened tasks. Verify that updates to answer counts and exception counts do not duplicate alerts.

In the regular preview, use the bell and Sound settings to preview all three sounds. Check meeting entry, leaving, resuming, ending and a new task notification with browser sound enabled. Toggle each category independently, save and reload. Check the visual feed with both muted. Repeat on physical mobile hardware before production release. The waveform tests measure generated samples and do not assess speaker output.

## Phase 4

Run `node tests/system.test.cjs` for storage rollback, stale writes, corrupt snapshots, response validation, rate limiting, timeouts, duplicate submission suppression and session invalidation. Run all earlier suites.

Run `py -3 preview.py --test` on a disposable browser origin. The test harness clears local preview records on that port. Never point it at user data. The normal journey injects failures during setup, task creation and answer submission. It checks rollback, retry, offline and reconnect notices, workspace status, job filters, discard confirmation and completion by the second member.

Use `/?w=390&dark&files`, `/?w=768&processXlsx` and `/?w=1440&processPdf` on port 8828. The log should end in PASS with no OVERFLOW entries. To inspect individual states use `/?w=390&stop=stale` and replace stale with session, access, corrupt, crash, storage, discard or status. These pauses end in stop by design. Check keyboard navigation and verify a session lock hides underlying form data.

## Phase 5

Run `node tests/billing.test.cjs` from the extracted Loreact directory. It tests integer IDR amounts, pending payment limits, failure, cancellation, expiry, rollback, duplicate suppression, workspace switching, release of unused reservations, partial and full refunds, profile history, role filtering and proposed HTTP requests.

Run `py -3 preview.py --test` with a disposable browser profile on port 8828. This test resets synthetic preview data on its origin. Check /?w=320, /?w=390&dark&files, /?w=768&processXlsx, /?w=1024&dark and /?w=1440&processPdf. Expect PASS and no OVERFLOW entries. The browser journey exercises a failed bank transfer, retry, pending payment, resumption, receipt, job approval, PDF generation and rendering, dispute, refund and expert access. Use &stop=billing, &stop=invoice or &stop=pdfCheck for inspection. No live provider is called.

## Phase 8 acceptance

Run backend/tests/test_flows.py with pytest and node tests/delivery.test.cjs. Walk through docs/PHASE8.md with separate owner, expert and employee sessions. Verify an empty organization has no sample rows or transactions. Check failed tests, corrected uploads, dispute holds and early erasure rejection. Revoke access while another tab displays exports and verify refresh is required. Run tests/browser-flow.html only on a disposable preview origin with synthetic data. Confirm CSV escaping and source links at phone and desktop widths. Test Supabase mail delivery separately in staging.

## Phase 9 replay

Use the test environment from docs/PHASE8.md. Run python -m pytest -q in backend. From the same directory run python tests/replay.py and open http://127.0.0.1:8829/?320dark, http://127.0.0.1:8829/?768 and http://127.0.0.1:8829/?1280 in Chrome. Expect 18 pages PASS. This loopback-only harness generates temporary SQLite fixtures, serves an isolated client, and compares submitted payloads with the recorded requests. Stop it with Ctrl+C. Keep fixtures off deployed sites.

Run python preview.py --test from the root using a disposable browser profile. Test http://127.0.0.1:8828/?w=320&dark&processPdf and http://127.0.0.1:8828/?w=768&processXlsx followed by ?w=1440. Each run resets local preview data on the test origin. Run node test-logic.cjs and each .cjs and .mjs test in tests individually.
