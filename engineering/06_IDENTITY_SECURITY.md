# Authentication, authorization and threat model
## Provider integration
Use Supabase Auth for password and Google OAuth (not custom password hashing). Server exchanges authorization code using PKCE and state, allowlisted exact callback, verified provider identity; bind pending intent and terms consent, no open redirect. Server stores opaque cookie session; verify provider token expiry, refresh securely, revoke on password/account actions. Signup with verified email, generic recovery/resend responses, rate limits. Email reset/verification use provider-supported flow; current UI token fragment is not a guarantee of provider compatibility, adapt to documented callback. Local demo credentials are synthetic and must not be deployed as real shared admin. Competition: create isolated per-visitor sandbox or restricted seeded account with reset and quotas; never let one visitor read another's uploaded file. No confidential inputs allowed.
## Permission matrix
| Permission | Employee | Expert | Finance | Admin | Operator |
|---|---|---|---|---|---|
| jobs.read/create/cancel own permitted | yes | read | read | yes | support scoped |
| review.resolve | no | yes | no | only if expert grant | no |
| interviews.create/answer, rules.draft/test | no | yes | no | explicit expert grant | no |
| rules.approve/retire | no | explicit approver | no | explicit approver | no |
| results.preview | scoped | scoped | scoped | scoped | audited support |
| results.settle | no | no | yes | explicit finance grant | no |
| results.export | scoped entitlement | scoped entitlement | scoped entitlement | scoped entitlement | no default |
| disputes.open | yes | yes | yes | yes | no |
| refunds.resolve | no | no | no | no | independent authorized operator |
| workspace.manage/invite/remove | no | no | no | yes | no default |
| account.self | yes | yes | yes | yes | yes |
Server resolves membership and resource tenancy; deny by default. Admin is not automatically expert/finance in commercial mode; demo may intentionally grant all for walkthrough and label it. Last owner cannot remove self without transfer. User preferences cannot change legal/financial settings. Reauth for account deletion, password/email changes and high-risk settlements; enforce review thresholds agreed by company. No untrusted role input. UI grants advisory only.
## Threats and controls
- Cross-tenant IDOR: query by workspace + ID, composite FK, private projections, storage access scoped; test all methods and cache paths. Unpaid result leak: no full dataset in frontend, logs, review, audit, search, raw JSON, signed URLs or background cache. Review reveals only fields necessary for issue; cumulative preview budget fixed per canonical source+contract, avoid repeated reupload harvesting; cannot prevent copying allowed samples or raw source already owned.
- Prompt injection: documents/transcripts are untrusted data, not instructions; strict tool schema, allowed job resources, no shell/network/SQL/eval/payment tools, independent validation. No claim of complete injection prevention. LLM output is untrusted; escape in UI and exports.
- File abuse: stream limits, MIME/magic checks, reject encrypted/active content, bounded ZIP decompression, quarantine, isolate parser with CPU/memory/time limits/no network, no user-controlled paths; commercial AV scan and patch process. Never open macros or execute formulas.
- Session/CSRF/XSS: HttpOnly cookie, HTTPS, rotate, origin + CSRF, CSP after removing inline scripts or adding nonces, escape every interpolated value, no dangerous HTML injection, security headers, no secrets in browser. Rate limits per IP and account, lockout with recovery; avoid account enumeration. Protect OAuth redirect and callback.
- Cost abuse: quotas, max model tokens/steps, stop on repeated identical tool calls, inference budget ledger, per-tenant concurrency, no free unbounded demo. Reconcile queue/credit balances daily. Log actor and trace IDs; redact secrets and source text. Store only necessary data. Backup restore and incident runbook required. No security certification claims.
