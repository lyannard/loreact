# Loreact authoritative build instructions

Read `engineering/START_HERE.md` first. The engineering package defines the proposed backend target and supersedes inconsistent historical feature descriptions; existing API contract remains compatibility baseline as explicitly amended in `engineering/04_API.md`. Preserve existing frontend and demo mode. Work only on assigned branch, verify actual source, run tests and disclose missing work. See `engineering/prompts/BUILD_AGENT.md`.

# Engineering handoff for Loreact

- Read docs/FEATURES.md and docs/API_CONTRACT.md before changing interfaces. Agree shared request/response schemas and state transitions before parallel coding.
- Keep HTML/CSS/JS frontend and existing brand. Do not rewrite UI framework without a justified change. Keep demo adapter visibly separate from real backend. Never use fake model outputs as evidence of actual AI.
- Create isolated branches for identity/workspace, AI/knowledge, document/verification, settlement/security. Merge via reviewed PRs with tests. Update contract, test plan and README when schemas change.
- No secret keys, tokens, real documents or credentials in repository. Only synthetic fixtures or authorized open data. Require backend access checks for every read/write; no CSS-only locking. No direct payment access for LLMs. Do not execute generated arbitrary code.
- Treat documents as untrusted data; use a constrained tool allowlist, Pydantic/JSON schema, input validation, quotas, timeouts, and audit records. Keep raw source references. Missing data stays unknown. Human approval gates precede rule activation, sensitive updates and settlement. Pinned versions are immutable.
- Use exact decimal arithmetic and atomic/idempotent ledger transactions server-side. Do not trust client calculations. Preserve correction/dispute pathway. No real payments until launch review and reconciliation tests pass.
- Maintain clear error/loading/empty states, keyboard support, mobile usability and reduced motion. Avoid meaningless analytics and unsupported claims.
- Before merging: syntax check, logic/API tests, end-to-end synthetic workflow, role/tenant isolation, real model tool logs, no sensitive leakage, accessibility checks. Declare AI assistance according to guidebook; human teammates must understand and validate all core logic.
