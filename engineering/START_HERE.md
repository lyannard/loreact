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

# Loreact B04 | Expert interviews and verified rules

[Run locally, test and configure B04](../docs/B04.md). Database head is 0008_knowledge. Start-B04.cmd runs the guided interview and rule workflow with synthetic accounts. Model and speech providers are opt-in. Prior release notes follow.

---

# Loreact B03 | Private document intake

Use the [B03 setup, API and verification guide](../docs/B03.md). Start-B03.cmd launches the local stack with synthetic identity and test inspection. Database head is 0007_documents. The notes below describe earlier releases.

---

# Loreact B02

Start with [B02 setup and staging](../docs/B02.md). Use Start-B02.cmd for a local test inbox. For real accounts configure Supabase, PostgreSQL and HTTPS as described in the guide. The database head is 0006_identity_flows. Earlier release notes below are historical.

# B00 • Local development

Read the [current setup and verification guide](../docs/B00.md) first. Windows users can run Start-B00.cmd from the extracted project. Use synthetic data only. No Supabase credentials are required. The other launchers and notes below describe earlier workflows.

---

# Loreact engineering handoff | 2026-12-16

**Phase 1 update (17 December):** Read `../PHASE1_STATUS.md` and `../backend/README.md` first. Identity foundation code is now present. The paragraphs below describe the original baseline and proposed later features, not the current identity implementation.
## Mission and scope
Build the real backend for the supplied static HTML/CSS/JS framework. Loreact processes non-safety-critical supplier component records for manufacturers and industrial distributors. Experts teach repeatable decisions; the model proposes bounded rules; an expert approves independently tested versions; an agent calls actual tools to turn documents into traceable records; authorized customers accept a specific result set and pay per eligible accepted record. Uncertain records stay unresolved. No physical stock sensing, machinery control, engineering certification, general autonomous code execution or guaranteed savings.

**Current truth:** source files in this ZIP are the latest account/onboarding frontend, not a functioning production backend. `demo-service.js` is a local synthetic implementation; `api-client.js` is an HTTP adapter with mocked tests. Account API rendering is disabled in `account.js`. The `engineering/` directory is the proposed implementation baseline, not evidence of implemented features. The provided SQL is a design seed, not a deployed or tested migration. No teammate repository was inspected. Do not merge blindly with another engine: map its capabilities to these contracts and record differences.

## Read in order
1. `../AGENTS.md`, this page, `01_PRODUCT.md`, `02_ARCHITECTURE.md`.
2. `03_UI_INTEGRATION.md`, `../docs/API_CONTRACT.md`, `04_API.md`, `contracts/endpoint_manifest.json`, `contracts/openapi.proposed.json` and `../docs/workspace-example.json`.
3. `05_DATA_MODEL.md`, `database/001_design_seed.sql`, `06_IDENTITY_SECURITY.md`.
4. `07_AI_ENGINE.md`, `08_RULES.md`, `contracts/rule.schema.json`, `contracts/tool_registry.json`, `prompts/`.
5. `09_DOCUMENTS.md`, `10_JOB_WORKER.md`, `11_RESULTS_BILLING.md`.
6. `12_TEST_ACCEPTANCE.md`, `fixtures/`, `13_DEPLOYMENT.md`, `14_DELIVERY_PLAN.md`, `TASKS.md`, `15_COMMERCIAL_GATES.md`, `16_SOURCES.md`.

## Precedence and compatibility
These engineering documents define the target. Existing `docs/API_CONTRACT.md` is the wire compatibility baseline; `04_API.md` explicitly overrides unsafe/ambiguous behavior. `docs/FEATURES.md` is historical inventory. `workspace-example.json` is a legacy illustrative projection, not a golden security fixture. Implement the client and server together where a breaking change is marked. No invisible behavior changes. Open an ADR for decisions not specified; do not invent vendor credentials, model metrics, customer data or API capabilities.

## Release profiles
- LOCAL_DEMO: existing frontend, synthetic only; no backend claim.
- COMPETITION: real server, actual AI, actual CSV/PDF/XLSX for supported formats, constrained sandbox workspace, synthetic credit ledger, preconfigured authorized demo identities. Real auth/session isolation; no real payments or confidential uploads. Public website and demo access. Freeze code 6 Jan 2027 23:59 WIB; maintain same release through 19 Jan 23:59 WIB. Public poster preview no login. Confirm AI coding assistance scope with organizer; disclose and understand core code.
- COMMERCIAL: disabled until `15_COMMERCIAL_GATES.md` is signed off, including independent security/legal assessment, payment reconciliation, model benchmarks and customer validation. Do not imply a demo is certified or production-ready.

## Build discipline
Create backend in `backend/`, preserve frontend paths. Start with contracts and a vertical slice. Record exact package versions and model artifact digest after testing. No live secrets or customer data in Git. Run all test gates, report failures, and do not mark unimplemented features complete. Use `BUILD_STATUS.md` (template) to track commits and evidence. The OpenAPI file is a proposed contract, not generated from an implemented server; extension DTOs need completion. This handoff cannot guarantee a defect-free implementation; human review and deployment testing are mandatory.
