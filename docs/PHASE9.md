# Phase 9 | Workflow and interface audit

## Release decision

Use this build for demonstrations and staging. Live supplier data and commercial billing still require release review. Phase 9 keeps database revision 0004_workflows. Install the backend and client together. Follow the [Windows setup](PHASE8.md) for a clean install or upgrade. Preserve your private settings and encryption key.

## What changed

| Area | Finding and correction |
|---|---|
| Homepage | The registered site sent Get started and Try the demo to login. They now open signup and the interactive example respectively. The standalone homepage remains unchanged. |
| Identity | A consumed recovery key could leave a user with a lost device unable to replace it. A recovery sign-in rotates the key. Save the replacement offline. A wrong current password no longer redirects a signed-in user to login. |
| Navigation | One registered Inbox now combines assigned tasks, scheduled interviews, correction requests, disputes, and approvals. Notifications remains a timeline. Marking updates read no longer fills a blank work profile with invented answers. |
| Interviews | Scheduling rejects past dates. Completed interviews use the completion time. Unfinished scheduled interviews can be reopened. Unsaved answers are still discarded when the dialog closes. |
| Rules | Approval now requires the server to check a complete row and each missing required field. Failed custom scenarios also block approval. Editing resets tests. One draft revision per active source prevents conflicting approvals. Authors and managers can withdraw a draft. Approved versions are immutable. |
| Data entry | File mapping now checks mandatory values, duplicate SKUs ignoring case, numeric formats, positive dimensions and field lengths before submission. The review table shows row references. The reader accepts up to 200 rows per file and the API up to 250 rows within 256 KiB. |
| Results | Returned jobs can be cancelled. Registered jobs display dispute and archive states consistently. Demo downloads, duplicate disputes and settlement are blocked during dispute review. Downloads previously saved cannot be recalled. |
| Exports | Search includes document names and source references. CSV column labels identify package price. Exports guard against repeated clicks during authorization. |
| Administration | Owners can update archive retention without entering billing information. A dispute blocks manual erasure. Counts survive content removal. Multi-line task and correction notes are accepted. |
| Mobile | Larger registered touch targets, fields at 16 px on small screens, improved keyboard navigation and a shorter export search prompt. |

## Verification coverage

- The FastAPI suite covers identity, confirmation and reset, sessions, replacement recovery keys, origin and CSRF checks, role changes, tenant separation, support roles, staff cases, retention, workflow transitions and registered page resources. Tests use temporary SQLite databases and a simulated identity provider.
- The demo browser flow exercised signup and return login, organization creation and joining, interview, rules, mapping, holds, payment failure and retry, invoice PDF rendering, refunds, corrections, analytics, support and employee assignments. Tested at 320, 390, 768 and 1440 CSS pixels. The 320 run used a PDF and the 768 run used a workbook.
- The registered replay checked all 18 ordinary owner destinations at 320, 768 and 1280 CSS pixels. It compared 13 client writes against requests accepted by the test API. It covered a written interview, rule checks, CSV mapping, acceptance, dispute and resolution, retention and task status. It uses recorded test responses and synthetic identities. Staff access is tested separately in the backend.
- Homepage evidence confirmation enabled the second sample record. Reset restored the review requirement.
- JavaScript suites exercise document handling, pricing and refunds, onboarding, analytics, work, knowledge checks, export escaping, adapters and failure handling. See [test plan](TEST_PLAN.md).

## Release limits

Registered interviews use written questions and required-field checks. They do not run a live AI or video service. Registered billing saves contact details only. Real payments, automatic reconciliation, direct ERP sync and outbound invitations are unavailable. Share the code privately with the invited address. Live email verification requires a configured Supabase project.

A dispute pauses the normal download controls. Authorized reviewers can see mapped rows in their workspace. Commercial result withholding requires server-side redaction and paid delivery enforcement. Archive removal does not purge backups, earlier downloads or audit metadata. Organizations have a 500-item capacity. A sole owner must transfer ownership before requesting account deletion.

These results do not cover every role and browser combination, physical mobile devices, assistive technologies, production load, a live mail provider or an independent security assessment. Check those environments before launch.
