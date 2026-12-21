# Implementation plan for three humans and coding agents
Deadline 6 Jan 2027 23:59 WIB, internal freeze 1 Jan. This is proposed sequencing, not guarantee. Team must understand all code; check organizer permission for extensive agent generation and declare AI assistance. Use separate worktrees/branches and shared contract; do not let several agents mutate migration history or schema independently. One human owns merge/review and decisions. No autonomous deployments/payments or secret access. Agents can write tests and implementation within assigned tasks; human approves PRs.

| Date | Owner A (UI/integration) | Owner B (AI/processing) | Owner C (backend/security) | Exit gate |
|---|---|---|---|---|
| Dec 16–18 | inventory UI calls, align schemas/errors | benchmark provider & DSL contract | scaffold DB/auth/tenant, migrations | G0 |
| Dec 19–22 | live login/jobs/account, polling | CSV/XLSX/PDF parser + evidence | private storage, quote/queue/reserve | G1 and supported file upload |
| Dec 23–25 | interview/rule review/test UI | actual adaptive interview, compiler, interpreter | rule versions/approval, worker leases | G3 behavior change |
| Dec 26–28 | job logs, review, results | real agent loop, validation, exception tests | checkpoints, review versioning | G2 |
| Dec 29–31 | settlement/export and onboarding | end-to-end actual model eval | atomic ledger, preview projections, isolation | G4 |
| Jan 1–3 | freeze scope, browser QA | benchmark/failure fixes | deploy, restore, concurrency/security tests | G5 |
| Jan 4–6 | proposal/poster/video/pitch | prepare technical defense | final commit/deploy smoke test | submit |

Critical path: one real adaptive interview -> new tested rule -> approved -> actual unseen supported source -> real tools -> review -> locked preview -> simulated settlement -> real export. If schedule slips, reduce document variety and workload, not real AI, approval, security or demo functionality; update proposal truthfully. Defer real payment, public signup, advanced notifications, enterprise integrations, scanned drawings and multi-tenant commercial scale. Do not claim unsupported PDF/XLSX if only CSV works; clearly document scope.
## Agent work ticket format
ID; objective; owned paths; upstream contracts; out of scope; exact acceptance tests; migration/API impact; security constraints; commands run; evidence; unresolved issues. Every agent begins by reading AGENTS and engineering docs, inspects actual code, writes plan, tests then implementation, reports diff/test results. Never invent success or change interface without ADR. Reviewer agent checks tenancy, prompt injection, state/ledger races, failure paths. Tester agent runs independent tests. Human merge after review.
