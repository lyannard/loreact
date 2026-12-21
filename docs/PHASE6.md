# Loreact Phase 6

## Choose the right application

**Start-Registered.cmd** launches the FastAPI application on Windows after setup. It uses verified accounts, persistent organization data and server-side permissions. The original homepage assets are included. The public catalog illustration remains a sample. Only the signed-in workspace reads organization data.

**Start-Loreact.cmd** runs the separate browser demo on port 8827. Use fictional @example.com addresses and throwaway passwords only. Local storage is editable. Existing demo credentials, balances, roles and jobs never become real accounts or records. Never place either mode behind the other on the same origin. Never serve this ZIP or its root folder directly on the web.

## Windows 10 setup for registered users

Extract to a new folder. Open Command Prompt in the extracted Loreact folder. Use Python 3.12 and a dedicated development database. Existing installations should back up their database and keep their configuration private before upgrading.

```bat
cd backend
py -3.12 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -r requirements-test.txt
if not exist .env copy .env.example .env
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
python -c "import secrets; print(secrets.token_urlsafe(48))"
notepad .env
```

Generate secrets only for a fresh installation. Set SESSION_ENCRYPTION_KEY and CSRF_SECRET to the separate generated values. Keep them out of version control, screenshots and chat. Leave APP_ENV as development and set PUBLIC_BASE_URL to http://localhost:8000 without a trailing slash. For a disposable local database set DATABASE_URL to sqlite:///./loreact.db. Production requires PostgreSQL and an HTTPS origin.

1. Configure an existing Supabase Auth project with email and password, mandatory email confirmation, numeric OTP templates for signup and recovery, and working SMTP. Set SUPABASE_URL and SUPABASE_PUBLIC_KEY. Use a publishable key. Never paste an elevated service key into the application.
2. Set TERMS_FILE and PRIVACY_FILE to absolute paths of approved UTF-8 plain text files outside the project. Use forward slashes in Windows paths. Set POLICY_VERSION. Keep REGISTRATION_ENABLED=false until verification and policies are configured, then enable it in .env. Set up provider-side abuse limits too.
3. In that same terminal run the following commands. Apply migrations once per database. The launch script never silently changes the schema.

```bat
python -m pytest -q
python -m alembic upgrade head
cd ..
Start-Registered.cmd
```

4. Open http://localhost:8000/signup.html on this PC. Sign up, verify the code sent by the identity provider and confirm the workspace policies. Add your name and role. Create an organization. The backend assigns ownership. Your job title never grants permissions.
5. Open People and create an invitation for a second verified email. Share the code privately. Invite emails are manual. In a second browser profile sign up, verify and choose Join. A code alone grants no access. Invitations expire after seven days and are consumed once.
6. Use Interviews to record a written process. Propose a required-field rule, run checks in Test & validation, then approve it as an owner or admin. Map CSV, XLSX or text PDF columns in Jobs. Check the preview and submit. A manager reviews the resulting records and accepts them before the normal download becomes available. Inbox lists open assignments and reviews. Refresh to pick up changes from other users.

## Security and administration

| Capability | Owner | Admin | Expert | Employee |
|---|---|---|---|---|
| Organization settings, pause joining, rotate code, transfer ownership | Yes | No | No | No |
| Manage admins | Yes | No | No | No |
| Manage experts and employees, review audit, assign tasks | Yes | Yes | No | No |
| Record interviews, draft rules | Yes | Yes | Yes | No |
| Edit draft | Any | Any | Own | No |
| Approve or retire rules, accept imports | Yes | Yes | No | No |
| View jobs | All | All | Own | Own |
| View and complete tasks | All | All | Assigned | Assigned |
| Revoke own other Loreact sessions | Yes | Yes | Yes | Yes |

Rotating the code cancels invitations. Pausing temporarily prevents new invitations and joins. Transfers require the current owner's password and an existing admin. Previous owners become admins. A sole owner must appoint a successor before leaving or requesting account deletion. If no successor exists, contact the operator for an organization closure and retention review. This release records deletion requests and suspends workspace access. It does not purge data automatically.

Changes require a verified session, matching origin, session-bound CSRF and an authorized role. Every accepted organization change writes an audit entry in the same database transaction. The security view lists the most recent 100 changes and the current user's sessions. Revocation blocks subsequent Loreact requests. It cannot recall downloaded files or erase information already displayed. Existing sessions expire within one hour. Removed members' open tasks return to the owner.

## Boundaries and next phase

The written workflow works with actual user input. There is no live AI call, automatic model inference, payment gateway, generated charge, credit balance, invoice or automatic invitation mail in the registered workspace. Notifications are an in-app review queue. The demo retains the richer simulations. No commercial settlement or paywall is enforced. Submitted mapped values are visible to authorized reviewers and submitters before acceptance. Client-supplied source references provide context only. The server validates values against the active rule and stores mapped data, columns and source rows. It does not independently authenticate document provenance or retain original files.

This build limits browser imports to 200 records, API imports to 250 records and the serialized command to 256 KiB. Each organization has a 500-item limit and a two-million-character work data budget. Move to paginated storage and asynchronous processing before larger pilots. Do not submit confidential supplier files until the operator has reviewed handling, retention and backups.

Before public rollout test real SMTP, OTP, PostgreSQL concurrency and least-privilege grants in staging. Verify account recovery, operator deletion, backup restore, logs and incident response. Add provider-enforced MFA for privileged users, monitor failed access, review dependencies and obtain an independent security assessment. Never expose the private schema via a public data API. Configure TLS, trusted proxies and accurate client IP handling. See backend/README.md for deployment details.
