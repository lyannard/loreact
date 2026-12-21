# Build backlog and branch ownership
All tasks pending. Dependencies are blocking; no agent should write outside owned module without coordination.

| ID | Owner | Dependency | Deliverable / test |
|---|---|---|---|
| T01 | C | none | backend layout, lockfile, env, health, clean migration, CI (G0) |
| T02 | A+C | T01 | exact API contract review, typed DTOs, route smoke tests |
| T03 | C | T01 | Supabase identity, opaque session, CSRF, tenant isolation AUTH-01/02 SEC-01/02 |
| T04 | A | T02,T03 | auth/account/workspace UI, first-visit opt-in, role visibility UX-01/02 |
| T05 | B | T02 | provider benchmark and strict tool registry AI-01/03 |
| T06 | B | T02 | parser, source locator and validation DOC-01/02 |
| T07 | C | T01,T03 | storage, quote validation, reserve, queue, lease/fence JOB-01/02 |
| T08 | B | T05 | adaptive interview, confirmed summary, compiler DSL RULE-01/02 |
| T09 | B+C | T08 | immutable rule version, regression and approval RULE-03 |
| T10 | A | T08,T09 | interview/rule/test UI + approval hash and polling |
| T11 | B | T05,T06,T09 | real executor, independently checked provenance, injection AI-02 |
| T12 | C+B | T07,T11 | persisted review/exception/version, retry/cancel REVIEW-01 |
| T13 | A | T07,T12 | real jobs, source/evidence and review UI |
| T14 | C | T12 | result freeze and bounded projection SEC-04 |
| T15 | C | T14 | atomic settle/cancel/refund + entitlement BILL-01/02/03 |
| T16 | B+C | T15 | accepted-only export CSV/XLSX EXPORT-01 |
| T17 | A | T14,T15,T16 | acceptance confirmation, result delivery, billing UI |
| T18 | All | T01–T17 | actual deployment, gold eval, full E2E, restore, docs/video G5 |
| T19 | All | G5 | later commercial gates G6; no real money before signoff |

## Definition of done
Code committed, tests run (not merely authored), logs and actual output supplied, no secrets or customer data, API/DB changes coordinated, review complete, all failure cases covered, BUILD_STATUS updated. Report blockers. Agents must not claim completeness from a generated code diff.
