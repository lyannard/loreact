# Loreact Phase 7

## Try the demo

Open Start-Loreact.cmd, use an @example.com account and create an organization. Finish an import to populate Analytics. Open Support, submit a category and select Preview staff console. Claim the request, choose a resolution and return to the organization view. All preview data stays in the current browser. Only demo administrators see these pages.

## Upgrade registered workspaces on Windows

For a fresh install, follow [Phase 6](PHASE6.md) first. For an upgrade, keep the Phase 6 database and private settings. Stop the application, make a tested backup and extract into a new folder. Do not overwrite your private configuration. Run these commands in Command Prompt from the new Loreact folder with backend/.env configured for your database.

```bat
cd backend
py -3.12 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -r requirements-test.txt
python -m pytest -q
python -m alembic upgrade head
python -m alembic current
cd ..
Start-Registered.cmd
```

Phase 7 used 0003_operations. For current installations expect 0004_workflows. Apply migrations once per database. The generated PostgreSQL review SQL describes a new installation. Use Alembic for existing installations. A downgrade discards the support history. Restore backups if recovery is necessary.

## Organization analytics

Only Owners and Admins see Analytics and Support. Analytics uses the already-authorized workspace snapshot in memory. Refresh for changes by another user. No tracking service receives workspace information.

- Pick 7, 30 or 90 calendar days ending today in Jakarta. Counts compare the same number of previous calendar days. Today's partial data can affect comparisons.
- Jobs and records use their submission date and latest visible state. Accepting an older job updates its original submission period. The report does not reconstruct historical snapshots.
- The acceptance rate divides accepted rows by all submitted rows. Pending rows stay in the denominator. No submissions yields a dash. Acceptance measures customer decisions and cannot establish model accuracy.
- Registered jobs are accepted as a whole. In the demo, cancelled jobs are omitted and verified rows from settled jobs count as accepted. A refund changes billing only.
- Select a chart interval to narrow the job list and workload breakdown. The rule filter combines versions using the same name. The breakdown appears when two or more rule names are present. Select a job for its details.
- CSV downloads contain daily WIB dates, job count, submitted rows and accepted rows for the entire period and rule filter. The file excludes supplier identifiers, job names, individual records and user data.
- Open work is a current, organization-wide count across all dates and rules. Task counts can overlap with jobs because the demo may create a task for an exception.

## Internal administration

Leave STAFF_USER_IDS=[] to keep staff access off. To enable it, an operator verifies each staff identity independently and adds its immutable Supabase user UUID to the JSON array in the private backend environment. Use quoted UUID strings, restart all backend instances and sign in with a designated account. A company role, job title or email domain cannot grant staff access. Use separate staff accounts with no customer memberships. Remove departed staff from the list, restart all instances and revoke their sessions.

Open Staff console and confirm the current password. The grant ends after ten minutes or when the sign-in expires, whichever comes first. Lock the console when done. Never grant this privilege to demo users. Configure provider MFA and independent access reviews before public deployment. This release implements password reauthentication only.

1. A company Owner or Admin chooses an issue category under Support. The server binds the organization and authenticated requester. Only one unresolved case per category is allowed per organization. The queue accepts no files, pasted documents or free text.
2. Staff see service counts and case metadata. Search by request or organization UUID prefix. Filters include active, mine, open, in review, escalated, resolved and all. Results are paginated in groups of 20. Counts cover the entire platform even while filtering.
3. Claim a case to review it. A member of the affected organization cannot act on that case. Only the assigned operator can release, escalate or resolve it. Another eligible operator can take over after 24 hours without an update. The overdue count measures time since original submission, including reopened cases.
4. Resolution requires a structured outcome. Refresh the organization's Support page to see the result. Reopening requires that no newer active case covers that category. Escalation puts a case into a shared queue. Notifications, email delivery and external helpdesk synchronization are outside this workflow.
5. The server logs successful console reads, unlocks, locks, submissions and transitions. Recent activity shows 30 events excluding routine reads. Staff access supplies no document, invoice, password, session token or customer email viewer. No impersonation, payment changes or automatic deletion are available. The privacy count includes all profiles with a deletion request on file. Operators still handle deletion separately.

## Verification boundaries

Automated API tests use SQLite and a simulated external identity provider. PostgreSQL migration SQL ran against a standalone database. Browser tests used local demo accounts and isolated synthetic view fixtures. Validate hosted PostgreSQL concurrency, real Supabase and SMTP, operational monitoring, audit retention, backups and permission reviews in staging. No production data, live payment processing or live model calls were used.
