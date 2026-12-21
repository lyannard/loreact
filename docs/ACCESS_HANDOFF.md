# Phase 6

The signed-in workspace uses backend/app/workspace.py and frontend_phase1/secure.js. Follow [Phase 6](PHASE6.md) for current behavior. The earlier migration notes below describe the separate demo.

## Previous phases

# Account and organization integration

## Current boundary

FastAPI under backend/app/main.py is authoritative for the existing identity API. The real client uses frontend_phase1/phase1.js, pre-authentication CSRF, policy consent, session cookies and the authenticated /api/v1/account projection. Signup depends on enabled provider confirmation. Email confirmation is required before session creation. Use the existing verification and resend endpoints. The demo's local challenge display must never be bundled into the production account path.

The workspace controller in studio.js currently reads a local projection and writes through save(), enter(), finishSetup() and the demo service. Replace those reads and writes with authenticated calls before serving that UI to real users. Do not trust membership roles, display email, code generation, browser-side fees or invitation timestamps from the client. The proposed adapter in engineering/contracts/onboarding-client.mjs accepts an injected authenticated request function. It is tested for request shape and has no connected endpoints yet. The older /workspace client requires a workspace projection before its CSRF token is available. Bootstrap onboarding with the authenticated account CSRF token first.

## Proposed routes under /api/v1

| Method and path | Behavior |
| --- | --- |
| GET /onboarding | Return only current identity memberships, current organization, personal draft, step, revision, completion and tour state. |
| PATCH /onboarding | Accept step, answers and expected revision. Return 409 on stale drafts. Do not accept a client role. |
| POST /organizations | Create organization, allocate code and bind owner atomically. No duplicate creation on retry. |
| POST /organizations/{id}/invitations | Admin only. Store email, role and expiry, queue delivery after commit. |
| POST /organizations/{id}/invitations/{inviteId}/renew | Renew a pending invitation, record actor and new expiry. |
| DELETE /organizations/{id}/invitations/{inviteId} | Revoke a pending invitation. Preserve audit history. |
| POST /invitations/resolve | Take a six-character code. Only return a match for the authenticated verified email and a pending, unexpired invitation. |
| POST /invitations/{inviteId}/accept | Recheck identity and validity under a transaction lock. Consume once, create membership with assigned role and mark personal onboarding pending. |
| POST /organizations/{id}/onboarding | Save personal job, team, duties, tools and goal. Complete membership setup. |
| POST /organizations/{id}/select | Verify membership and return a fresh permission-filtered workspace. Drop previous workspace caches. |

The preview consumes the invitation at personal setup completion. The server should consume it at acceptance and persist pending profile setup to avoid replay and enable resumption. Default invitation lifetime in the preview is seven days. The organization code is stable and reusable. The short-lived email OTP is a separate credential. Preserve leading zeroes. Store the organization code as a unique six-character ASCII digit string with a database uniqueness constraint, allocate on the server and retry collisions. The namespace has 1,000,000 possible codes. Maintain an internal UUID for every organization. A code alone never establishes authorization.

## Release checks

Implement tenant-scoped queries, CSRF checks, idempotency keys, rate limits, audit records and transactional creation before cutover. Verify revoked, expired, already accepted and wrong-email invitations. Test two users accepting at the same time and two tabs editing the same profile. Recheck membership on every read and write. Never send another tenant's directory, quotes, transcripts or results to the browser. Remove sample controls from the live bundle. Keep the existing application closed on identity or bootstrap failure. Test live email delivery, password recovery, session expiry and actual deletion before commercial use.
