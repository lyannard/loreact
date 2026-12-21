# Phase 8 | Workflows and account protection

## Windows setup

For a browser-only demonstration, run Start-Loreact.cmd. Use synthetic data. For verified accounts configure the private environment, Supabase email codes, database and policy settings described in [Phase 6](PHASE6.md). Preserve your encryption key. Losing it can lock users out of their authenticators.

For an upgrade, stop the old server, back up the database, extract to a clean folder and transfer private settings to backend/.env. From the extracted Loreact directory run these commands in Command Prompt.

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

Expect revision 0004_workflows. Keep the app and migration together. A downgrade drops authenticator and preference columns. Restore a consistent backup if a rollback is necessary. Review [Phase 7](PHASE7.md) for staff restrictions.

## How to run a job

1. Create an organization or accept an email-matched invitation with its six-digit code. Record responsibilities and work tools. Choose the tour or skip it.
2. Under Interviews, schedule a written interview with an expert or enter answers directly. Submit all three responses before closing the guided session. Responses in progress are discarded when the dialog closes.
3. Draft required fields from the interview. Choose Run checks in Test & validation. Edit a failed draft and retest before approval. Revisions preserve the prior rule until approval.
4. Map a CSV, XLSX or supported text PDF. Only mapped fields and references are submitted. Each job allows up to 250 rows. Reviewers can accept or request corrections. Submitting a replacement preserves the original job as superseded.
5. Search accepted rows in Data exports. Filter by document or keyword. Export all matches in CSV or JSON. A dispute pauses downloads until a manager responds and the opener confirms. Authorized reviewers can still see mapped rows. This is a review control, not a payment barrier.
6. Archive completed work. After the configured waiting period the owner can manually remove archived contents. The default is 90 days. Open disputes block removal. Audit metadata, counts, backups and prior downloads have separate lifetimes.
7. Under Security, add the private key to a time-based authenticator and confirm a fresh code. Save the single-use recovery key offline. Other sessions close. Wait for a new code before the next login. Disable with your password and a fresh code or unused recovery key. When you log in with the recovery key, save the replacement shown once. If you have lost the device, disable the old factor with your password and the new key, then enroll again.

## Account boundaries

Both workspaces use the same record search and delivery component. The demonstration uses isolated browser data, scripted calls, example decisions and simulated balances. Registered sessions use server roles and organization data. Registered rules check required fields with deterministic tests. Interviews are written. Billing stores contact details only. No payment collection, live AI conversation, automatic refunds, direct ERP synchronization or push delivery is enabled. Notifications update on workspace refresh. The workspace currently supports 500 work items per organization.

Test identity, email delivery, user permissions and backups in your own staging environment before accepting confidential uploads.
