# B01 update

Registered commands now send operation keys. Workspace changes append audit and outbox rows in a single transaction. Owners can delegate and revoke approval for Experts. All future commercial grants and rollouts remain inactive by default. See contracts/b01.json, BUILD_STATUS.md, docs/B01.md and backend/tests/test_boundaries.py. The B00 inventory below is retained for comparison.

# B00 feature and role inventory

The exact 29 routes and 38 command names are in contracts/b00.json. The build specification maps the 54 older proposals. This working inventory distinguishes existing tests from future parity checks. Owner and Admin are organization roles. Staff access is separate. Finance requires a later explicit grant.

| Workflow and actor | Sample site | Registered effect and recovery | Evidence or outstanding gate |
|---|---|---|---|
| Homepage and login tabs, visitor | Local entry | Shared mode switch, API preflight, retry on failure | Static link checks, browser checks pending |
| Signup and recovery, visitor | Sample credentials | Code delivered to test inbox, single use, resend, reject replay | scripts/smoke.py, Supabase delivery B02/B10 |
| Session, profile, MFA, account owner | Simulated | Persist account updates, reject unverified sessions, revoke sessions | test_identity, test_flows |
| Terms and deletion, account owner | Example policies | Acceptance and deletion request, retained history | test_identity, purge B09 |
| Company creation, transfer, invitations, Owner/Admin | Sample organization | Membership and command version checks, invalid invite denied | test_workspace, tenant policy upgrades B01 |
| Interview, assigned expert | Simulated call | Manual answers, scheduled meeting access and resume | test_audit, live voice B04 |
| Knowledge, expert and approving manager | Sample checks | Save drafts, test, approve or withdraw, deny stale edits | test_audit, executable expert rules B04 |
| Documents, authorized submitter | Samples | Manual mappings and imported rows, validation on invalid input | test_audit, protected source ingestion B03 |
| Tasks and notifications, assignee | Simulated events | Task state and seen markers, restricted visibility | work.test.cjs, durable dispatch B06 |
| Results, reviewer | Synthetic unlock | Manual acceptance and archive, no commercial entitlement | test_audit, fixed preview B07 |
| Funding and settlement, finance | Fictional money | No live charges, no fake wallet | billing.test.cjs covers demo only, B05/B07/B08 |
| Exports, authorized recipient | Synthetic files | Legacy delivery only, protected artifacts and ERP pending | delivery.test.cjs, B07/B09 |
| Reporting, manager | Sample trends | Existing workspace projections, reconciliation pending | analytics.test.cjs, B09 |
| Support, staff | Synthetic cases | Independent access checks, lock and case events | test_operations, B09 |

Track each future release by actor, action, resource, audit event, failure, browser proof and provider evidence. A sample success cannot close a registered feature gate.
