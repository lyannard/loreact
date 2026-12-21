# Knowledge verification and rule editing

## How to try it

In the local preview, sign up, create an organization and finish an expert interview using synthetic responses. Choose End & review interview. A completed interview without a linked rule can also be reopened under Expert interviews. Existing rules open under Rules & knowledge.

1. Compare the expert's answer with the proposed fields. Deselect anything the supplier can omit. SKU and name remain mandatory. Check negations carefully.
2. Flag an ambiguous decision with a note. Review the other topics. The decision summary lists the open issue and blocks creation. Return to it, correct the transcript if necessary and confirm. The original answer remains visible. Recheck field selections after a correction.
3. Save a draft before leaving. Switching topics saves the current review. Confirmation is separate from saving. The four decisions cover requirements, missing data, evidence for corrections and duplicate detection. The first interview answer is workflow context.
4. Confirm the summary and create a draft rule. In Validation, add a scenario with a missing required field and the expected outcome Verified. Run tests. The failure shows the input and the actual reason. Correct the rule or the expectation after checking the evidence. Save, rerun and approve only when all checks pass.
5. Revise the active version. Remove thread pitch from matching, enter a reason and create the revision. Expand Sample comparison to see how two bolts with different pitches are treated. Review the change before activation. Existing jobs keep their original snapshot.

## UX review

This is a heuristic review and synthetic browser test, not a usability study with customers.

| Risk observed | Design response | Acceptance check |
| --- | --- | --- |
| A keyword can occur in a negative statement | Show the exact answer next to the proposal and warn about possible exceptions | Enter “Pitch is optional” and check the warning and editable selection |
| An unanswered question looks like approval | Preserve pending and flagged states separately and require explicit confirmation | A flagged topic blocks draft creation |
| An edit silently changes an approved rule | Make a version with a reason, predecessor link and field changes | Earlier version remains active until approval |
| Users mistake an expected outcome for a passed test | Label expected and actual separately, open failures first and block activation | Editing a scenario clears previous results |
| A phone user must scroll past evidence to find tests | Provide a validation shortcut and move focus to results after a run | Check keyboard navigation and a narrow layout |
| Free text implies unsupported automation | Show supported policies and keep notes separate | Notes never become executable conditions |

The preview uses a single browser profile and one editing tab. The four review steps refer to the current five-question interview. Required fields and matching keys are configurable. Missing values and possible matches route to human review. Arbitrary exceptions, model inference, notification delivery and multi-user concurrency are outside this preview. A flagged note stays in this workspace. The demo supports mm and IDR. Do not rely on browser arithmetic for commercial settlement.

## Integration boundary

The review UI calls the injected service. knowledge.js defines the UI and constrained definition builder. demo-service.js provides the browser implementation. api-client.js contains proposed HTTP bindings under /api/v1. The Phase 1 identity server does not implement these routes. Keep the demo separate until authenticated workspace access, persistence and server validation exist.

Return a refreshed workspace projection after each mutation through GET /workspace. Each interview needs id, name, assignee, status, five ordered answers with question, answer, at (seconds), optional original, reviewVersion (initially 0), review and ruleId. Optional suggestions are ordered by decision and may include summary, concern, required or identity. Map model evidence to the corresponding stable source answers on the server. Never inject model HTML. Resolve additional or missing answer references before enabling this fixed workflow.

| Request | Proposed payload and response |
| --- | --- |
| PUT /interviews/{id}/review | expectedVersion and review. Increment the version atomically |
| PATCH /interviews/{id}/answers/{index} | expectedVersion, answer and current review. Validate the zero-based index against the immutable ordered transcript, retain the original and invalidate the affected decision |
| POST /interviews/{id}/compile | expectedVersion and confirmed. Return the draft rule id. The synchronous UI assumes a completed response. Add operation polling before enabling asynchronous compilation |
| POST /rules | name, source, required, definition, priorId and reason. Return the new id. Verify the definition against engineering/contracts/rule.schema.json and reject conflicting fields |
| POST /rules/{id}/scenarios | name, row and expected. Return stable id and version in customTests |
| PUT /rules/{id}/scenarios/{scenarioId} | Same inputs plus expectedVersion. Invalidate old results |
| POST /rules/{id}/tests | Run the actual interpreter. Return tests with name, row, expected, actual and reasons in the workspace |
| POST /rules/{id}/approve | expectedVersion, definitionHash and scenarioHash. Reject stale hashes and failed tests. Retire active ancestors in the same transaction |

Review contains step (0–3 or 4 for summary), required, identity and four decisions. Each decision has a state of Pending, Flagged or Confirmed and a note of at most 600 characters. A flag requires a note. The server must reject empty field sets on confirmation, unsupported keys and incomplete decisions. A linked rule carries immutable knowledge with interviewId, source answers, notes and decisions. Restrict transcript reads and exports to authorized members.

Authenticate and authorize every read and mutation in the active organization, enforce version checks, compute approval hashes on the server and audit the actor. Return 409 on stale state and require a fresh read. Implement durable idempotency and recovery across timeouts before production. Existing mock tests cover request shapes only. The optional compareRules(id) is local and can be backed by a server-projected comparison in a future integration.

## Verification

Run node tests/knowledge.test.cjs, node test-logic.cjs, node tests/api-client.test.cjs and node tests/onboarding.test.mjs. Use python preview.py --test only on its separate test origin, which clears synthetic preview storage. Use /?w=390&stop=review or /?w=768&stop=failed&dark to inspect individual screens. The synthetic flow passed in Chromium at 320, 390, 768, 1024 and 1440 CSS pixels. These checks do not establish physical-device or cross-browser compatibility.
