# Loreact B07 | Protected results and delivery

[Setup, API, upgrade and test plan](docs/B07.md) · [Route inventory](engineering/contracts/b07.json)

Run Start-B07.cmd for the local pilot. Database head is 0011_results. Results now require explicit finance approval of the reviewed version. Export access is checked separately. Paid settlement uses isolated tests only. Live funding and accounting remain in B08. Earlier release notes follow.

---

# Loreact B06 | Processing and human review

[Run, test and configure B06](docs/B06.md) · [Route inventory](engineering/contracts/b06.json)

Start-B06.cmd runs the local pilot. Database head is 0010_processing. Registered jobs now resume from encrypted checkpoints, route exceptions to people and require current review decisions. Processing uses isolated table parsing and deterministic rules. External delivery, live credentials and commercial settlement still require later validation. Prior release notes follow.

---

# Loreact B05 | Quotes and reservations

[Setup, permissions, API and tests](docs/B05.md) · [Route inventory](engineering/contracts/b05.json)

Run Start-B05.cmd for the local zero-fee pilot. Database head is 0009_reservations. A human approves a server-priced quote before automatic checks. Review and cancellation are separate actions. Live services, commercial settlement and payment collection remain outside this release. Earlier notes follow.

---

# Loreact B04 | Expert interviews and verified rules

[Run locally, test and configure B04](docs/B04.md). Database head is 0008_knowledge. Start-B04.cmd runs the guided interview and rule workflow with synthetic accounts. Model and speech providers are opt-in. Prior release notes follow.

---

# Loreact B03 | Private document intake

Use the [B03 setup, API and verification guide](docs/B03.md). Start-B03.cmd launches the local stack with synthetic identity and test inspection. Database head is 0007_documents. The notes below describe earlier releases.

---

# Loreact B02

Start with [B02 setup and staging](docs/B02.md). Use Start-B02.cmd for a local test inbox. For real accounts configure Supabase, PostgreSQL and HTTPS as described in the guide. The database head is 0006_identity_flows. Earlier release notes below are historical.

# B00 • Local development

Read the [current setup and verification guide](docs/B00.md) first. Windows users can run Start-B00.cmd from the extracted project. Use synthetic data only. No Supabase credentials are required. The other launchers and notes below describe earlier workflows.

---

# Phase 9 | Workflow and interface audit

Read [Phase 9 changes, test coverage and limitations](docs/PHASE9.md) and [Windows setup](docs/PHASE8.md). Registered workspaces require revision 0004_workflows.

# Loreact | Complete development package

**Phase 6** — Start with [Registered workspace setup](docs/PHASE6.md). Use Start-Registered.cmd after backend configuration for verified accounts. Start-Loreact.cmd opens the standalone demo only.

 The homepage, account screens, onboarding, interview and supplier processing workspace use one shared set of brand assets. The static preview and the registered workspace are separate launch modes. Do not deploy the preview as a secure application.

## Windows 10 | Try the browser demo

1. Extract the entire ZIP into a new folder. Do not overwrite a configured Phase 1 folder or copy its .env into the public preview.
2. With Python 3 installed, double-click Start-Loreact.cmd. Alternatively open Command Prompt inside this folder and run **py -3 preview.py**.
3. Open http://127.0.0.1:8827/ if your browser did not open automatically. Keep the terminal open. Use Ctrl+C to stop it. Do not double-click individual HTML files because the preview needs a single browser origin and Web Crypto.
4. Choose Sign up. Use a fictional @example.com address and a made-up password of at least 12 characters. The sample button fills the owner credentials. Copy the code from the preview inbox. A returning verified account goes to its unfinished setup or previous workspace.
5. Create a company, answer the onboarding questions and take or skip the tour. In People, invite a different example email, choose Expert, and copy the company's six-digit code.
6. Log out. Sign up with the invited address in the SAME browser profile and origin. Verify its email using the new preview inbox code. Join with the organization code. Complete only personal questions. The administrator can renew or revoke pending invitations. A job title cannot grant permissions.
7. Under Expert interviews start the meeting. Choose a synthetic CSV or use the built-in example. Type responses or use sample answers and Send. Leave and resume or complete all five topics. Compare the transcript with the four decisions, resolve flags, confirm the summary and create a draft rule. See docs/KNOWLEDGE_REVIEW.md for the UX review, integration contract and test steps. Run the validation suite and approve the tested version.
8. As administrator, choose Jobs → New job. Use a synthetic CSV, XLSX, text PDF or sample catalog. Check the suggested columns and preview the rows. See docs/DOCUMENT_IMPORT.md for limits, tests and API details. Check the reservation, review missing fields, inspect source evidence and approve eligible results. Download the CSV. The sample charges use simulated IDR credits. Each account can switch only among its own organizations.
9. Open **My tasks**. As an administrator, choose **New task** to assign a follow-up to a teammate. Check the Team tab, then sign in as the recipient in the same browser profile. Open the bell to view assignments. Under **Sound settings**, preview all three chimes and choose which ones play. See [Tasks and notifications](docs/TASKS_NOTIFICATIONS.md) for role and delivery limits.
10. Open **Help & support → Workspace status** to check the connection, browser storage and session. Read [System states](docs/SYSTEM_STATES.md) for recovery steps and limitations.

The preview's email codes, membership checks, transcripts and draft data are browser-local. No email, identity proof, model call, camera stream, bank transaction or production data isolation is provided by this mode. Use synthetic data. Use one tab for editing. Clear this origin's site data to erase all local preview accounts. The new access model starts with an empty directory and does not import old unauthenticated sample workspaces.

## Phase 5 | Payments, invoices and billing

As administrator or finance reviewer, open **Billing → Add credits**. Use the simulated QRIS or bank transfer flow. Check **Payments** for receipts and **Invoices** for accepted job charges and credit notes. Download PDFs or export activity as CSV. Read [Billing](docs/BILLING.md) for the full workflow, example calculations and live integration requirements. No real funds are collected.

## Registered workspace server

Follow backend/README.md in a separate terminal for Python 3.12, environment configuration, database migration, Supabase OTP email templates, policies, tests and Uvicorn. The server uses frontend_phase1/ for identity, account settings and the registered workspace. Its intentionally restricted route list never serves the simulated workspace. There is no automatic failover between these modes. Never expose the project directory with an unrestricted static server.

## Files and implementation order

- index.html, styles.css, app.js, liquid.js and assets/ supply the homepage.
- auth.css, rays.js, identity.js and auth.js supply the preview entry screens. Dashboard setup shares the original light-ray renderer.
- studio.js and studio.css handle profile setup, team management, tour, interview and verification. account.js handles the per-membership profile.
- dashboard.js, demo-service.js and sample-catalog.csv implement synthetic processing, approvals and settlement. api-client.js provides the older proposed workspace HTTP adapter.
- backend/ and frontend_phase1/ provide registered accounts, workspace administration, shared work records and tests.
- docs/ACCESS_HANDOFF.md describes the revised integration boundary. Read this before historical docs/FEATURES.md and docs/API_CONTRACT.md. The engineering/ package contains the proposed later-phase design, schemas, prompts, fixtures and acceptance gates. Its descriptions of older UI versions are historical.
- Run node tests/billing.test.cjs, node tests/system.test.cjs, node tests/work.test.cjs, node tests/documents.test.cjs, node tests/knowledge.test.cjs, node test-logic.cjs, node tests/api-client.test.cjs and node tests/onboarding.test.mjs. Run py -3 preview.py --test on the separate disposable test port 8828 for the synthetic browser journey. It replaces local preview data on that test port. Try /?w=390 or /?w=1440. Read docs/VERIFICATION.md for limits.

Do not set config.js to API mode to connect this build. That flag alone cannot supply missing workspace services or replace the local identity and team controller.
