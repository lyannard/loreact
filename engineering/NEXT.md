# B05 | Quote a job and reserve the maximum cost

Read [B04](../docs/B04.md) and the [roadmap](ROADMAP.md). Preserve revision 0008_knowledge, B03 source evidence, active rule digests and replay behavior. Bind new quotes to the exact mapping and rule versions. Invalidate unused quotes when the input changes. Never bill B04 assessments or historical manual records. Keep provider acceptance and real payment activation separate.

---

# B04 | Expert interviews and verified rules

Start with the [B03 runbook](../docs/B03.md) and [roadmap](ROADMAP.md). Preserve migration 0007_documents, approval history and the existing demo. Authorize reference access before every use. Pin evidence to an approved document, version and digest. Require consent for recording, support pause and resume, and test proposed rules before human activation. Never send private material to a provider without authorization. Keep commercial effects disabled.

---

# B03 | Receive and map private documents

Start from the [B02 runbook](../docs/B02.md), [test record](BUILD_STATUS.md) and [contract inventory](contracts/b02.json). Complete outstanding browser and hosted checks as credentials become available. Keep public registration, confidential inputs and payments gated until the applicable reviews pass.

Read [document requirements](09_DOCUMENTS.md) and [production roadmap](ROADMAP.md). Use a new migration after 0006_identity_flows. Preserve tenant controls, receipts, approved manual work and demo isolation. Implement authorized private quarantine, digest verification, isolated parsing, traceable mapping, approval and cleanup. Check the 200-candidate commercial limit, interruption, unsupported inputs, cross-company denial and membership changes. Do not promote existing manual imports into billable jobs.

---

# B02 • Complete identity, onboarding and invitation flows

Use docs/B01.md first. Keep 0005_boundaries and app/schema_b01.py immutable. Start with the offline suite and the PostgreSQL job in .github/workflows/b01.yml. Validate pending Windows, container, hosted proxy and browser checks. Never point pytest at a shared environment.

Preserve shared login/signup controls and the independent demo origin. Implement Google PKCE, email delivery through Supabase with custom SMTP, step-up for OAuth-only users, recovery and privacy workflows. Add protections against repeated invitation attempts and tune expiry, resend and acceptance UX. Preserve company codes as six-digit strings. Keep email verification codes exclusively in the recipient mailbox. Verify two unrelated tenants and revoked membership on every new route. Integrate future jobs through dispatch.enqueue and check both global and tenant activation before each sensitive effect. Keep previously visible manual records free from retroactive charges.
