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
