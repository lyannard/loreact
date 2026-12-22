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

# B04 | Expert interviews and rules

[Setup](../docs/B04.md) · [API inventory](contracts/b04.json) · [Review and CI](https://github.com/lyannard/loreact/pull/3)

PostgreSQL 16 passed 73 tests. SQLite passed 69 and skipped four PostgreSQL-only checks. Both emitted an existing Starlette/AnyIO deprecation warning. Tests include transcript correction, replay, stale writes, access boundaries, role changes, interrupted voice, malformed model replies, immutable rule revisions, rollback and changed behavior on an approved document. The browser suite uses synthetic accounts. Provider tests use doubles. Confirm the exact commit's GitHub checks before merging. Live model, hosting, real device and provider acceptance remain open.

---

# B03 | Private documents

[Runbook](../docs/B03.md) · [46 routes and 40 workspace commands](contracts/b03.json)

PostgreSQL 16 passed 62 tests. SQLite passed 58 with four PostgreSQL-only checks skipped. Both local HTTP stacks completed registered upload, inspection, approval and access denial for a second ordinary member. Syntax, Node regressions, build checks and release input scan passed. Both Python runs emitted an existing Starlette/AnyIO deprecation warning. See the exact commit's GitHub checks for Docker, ClamAV and Chromium results.

Hosted Supabase, production scanner signatures, deployment proxy, Windows, restore and retention acceptance remain open. Use synthetic inputs only until reviewed.

---

# B02 | Registered accounts and company onboarding

22 December 2026 · Database revision `0006_identity_flows` · [Setup and staging](../docs/B02.md) · [Contract inventory](contracts/b02.json)

| Check | Result |
|---|---|
| PostgreSQL 16.2 | 51 tests passed using isolated databases, including role restrictions, OAuth state and PKCE exchange, one-use reauthentication, account recovery, invitations, onboarding and revocation. |
| Filtered source tree | A separate file copy selected from the Docker input patterns ran the offline suite. 47 Python tests passed, four PostgreSQL-only checks skipped. Node suites, syntax checks and both static builds passed. |
| Native HTTP tests | SQLite and PostgreSQL both passed signup, local inbox verification, invitation, join, four saved setup answers, removal, stale access denial, logout and recovery. |
| Contracts | 39 API and health handlers, 40 workspace commands and 54 historical proposals. |
| [GitHub Actions on 920fdd0](https://github.com/lyannard/loreact/actions/runs/50952527736) | Both foundation and containers passed. The production image, Compose QA, local stack, real HTTP services, PostgreSQL suite and Chromium tests all succeeded. |
| Browser coverage | Registered signup, refresh during onboarding, tour or skip and demo isolation at 390 and 1280 px. Demo and recorded workspace regressions at 320 and 1280 px. |
| Open | Test Windows locally. Confirm real Supabase emails, Google redirects, secure address change, SMTP delivery and Vercel proxy behavior in staging. |

Counts overlap. One existing Starlette/AnyIO deprecation warning appeared. External provider boundaries used local identity or HTTP and SMTP test doubles. The filtered copy is a file inclusion check. Docker and Chromium were verified separately by GitHub Actions on Ubuntu. The development image now directs the pytest cache to the writable temporary directory. No production accounts were created and no external email was sent.

---


# B01 • 21 December 2026

Input Loreact_B00.zip SHA-256 c9273cd7ba4f6db1a5416c735923f322038cb69aadd0360666ed911d40120795. Local imported baseline 38996b2. App revision 0005_boundaries. See docs/B01.md and engineering/NEXT.md.

| Check | Result |
|---|---|
| B00 baseline on SQLite and PostgreSQL | 32 passed in each run |
| B01 Python suite with SQLite default | 39 passed, four PostgreSQL checks skipped |
| B01 Python suite with PostgreSQL 16.2 | 43 passed, including restricted roles, pooled scope, five simultaneous retries, competing workers and interrupted migration |
| JavaScript and packaging | Eleven Node suites, syntax checks and both static export inventories passed |
| HTTP smoke, simulated external identity | Native processes on SQLite and PostgreSQL passed account lifecycle and workspace creation replay |
| Backup rehearsal | SQLite backup restored. PostgreSQL custom dump restored into another local database and nine populated tables compared equal. Local group provisioning repeated with separate API and worker logins. |
| API inventory | 31 API/health handlers, 39 workspace commands and 54 proposals compared by literal path |
| Remaining checks | Windows, Docker runtime, Chromium, hosted Vercel, Supabase and provider credentials pending |

Tests used Python 3.12, Node 24 and preinstalled pinned dependencies. There is one deprecation warning from Starlette using an older AnyIO alias. The SQLite and PostgreSQL runs overlap. The PostgreSQL suite also includes SQLite backup coverage. No external service was activated. This is a local engineering milestone, with production approval still pending.
