# Tasks and notifications

Open **My tasks** to see your own assignments and available work for your role. **Due & overdue** includes open items due today or earlier. **Closed** keeps completed and cancelled tasks. Administrators can use **Team** to search and filter across the workspace, including tasks members created for themselves.

## Workflow

- Administrators can assign a task to a member or an invited user. Invitations must still be valid. Other members can create follow-ups for themselves. Removed or expired assignees' open manual tasks return to the administrator at the next sync.
- A manual task can move from To do to In progress to Completed. Completion is also available directly from To do. A creator or administrator may edit or cancel an open task. The assignee can reopen completed work. Restoring a cancelled task requires the creator or an administrator.
- Interviews belong to their selected expert. Rule testing, approval and record exceptions use the Expert queue. Failed jobs use the Employee queue. Delivery acceptance and open disputes use the Finance reviewer queue. Administrators can handle all queues.
- Claim shared work or return it to the queue. Open a linked task to act on the original interview, rule or job. Resolving the source closes the task automatically. Claiming a task conveys no additional permissions.
- Open the bell for an individual feed. Select an alert to mark it read and see its destination. Use the read controls or the unread filter to manage the list. The local feed retains up to 150 alerts per recipient. Progress counts change silently. Assignment, next step and deadline events can each generate an alert.

## Sound and delivery

The meeting simulator plays a rising chime on entry and a falling one when leaving or ending the call. A shorter chime announces new alerts during the session. Initial history loads silently. Nearby alerts are grouped into one sound within 950 ms. Meeting and notification preferences are separate for each member and workspace. Manual previews ignore mute settings. Visual notifications remain available.

The browser generates audio locally using Web Audio. Browser interaction, tab audio permissions and device settings affect playback. No audio files, microphone permissions or external services are needed. Closing a tab abruptly cannot guarantee a leave sound.

Use synthetic data and one editing tab. Demo state is stored in this browser profile. Switch accounts on the same origin to test handoffs. Due dates use local calendar days. Reminders refresh during workspace rendering and at day changes while the workspace is active. There is no background delivery, email, push, cross-device sync or production access control in this preview.

## Server handoff

The HTTP adapter expects GET /api/v1/workspace to include workspace.work with version, tasks, alerts and preferences. Return only permitted tasks, the caller's alerts and their own preferences. The local seen index is private to the simulator. The server must derive tenant, member, role and event recipients from authenticated membership, enforce transitions, validate destinations and recheck access on each destination read.

POST /api/v1/work/actions accepts a JSON object with command and expectedVersion. Require CSRF protection and idempotency, compare the version atomically and return 409 on a stale change. On success the client reloads the workspace.

| command.action | Additional command fields |
| --- | --- |
| create, edit | title, note, assignee, due (YYYY-MM-DD or empty), priority (Normal or High), id for edit only |
| start, complete, reopen, cancel, claim, release | task id as id |
| read | alert id as id, read boolean |
| readAll | none |
| preferences | meetings and notices booleans |

Validate the 100-character title and 1,000-character description limits. Record events with the same transaction as the underlying work, deduplicate by source transition and recipient, and schedule deadlines in the workspace timezone. Add authenticated update delivery and refresh on reconnect before enabling multi-user use. The Phase 1 identity server does not implement these routes.
