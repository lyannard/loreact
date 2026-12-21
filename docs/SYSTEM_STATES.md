# Error handling and system states

Open **Help & support → Workspace status** from the sidebar, or use the question mark in the header. Check again reads the browser's connection indicator, local storage accessibility and preview session. Online means the device reports a connection. It does not confirm that any remote service is healthy.

| Situation | What happens | How to continue |
| --- | --- | --- |
| Slow startup or missing script after the recovery layer loads | A loading or startup dialog offers a reload | Check the connection and preview server |
| Offline while the workspace is open | A persistent notice appears above the content. Reconnection clears it | Continue local work while the page is open |
| New workspace or unmatched job search | Jobs and Results explain when records appear | Open Jobs or clear the filters |
| Closing a changed task or prepared import | A confirmation keeps the current dialog underneath | Keep editing or discard |
| Storage limit during a task, interview answer or job save | The local command rolls back. The form remains available | Free storage, return to the form and submit again |
| Failed organization or directory save | Setup reverses incomplete creation where possible. A directory failure requires reloading the saved step | Check storage before retrying |
| An edit from another tab | The current view stops accepting writes. Unfinished visible text inputs can be selected for copying | Copy text locally if appropriate and reload |
| Session invalid or membership revoked | Work is hidden, open forms close and the interview timer stops | Log in again with an authorized account |
| Missing or unreadable local workspace | The preview stops instead of populating the organization with synthetic records | Preserve browser data and check the profile before troubleshooting |

## Boundaries

The static workspace stores synthetic data in the browser. Use one editing tab. A snapshot check reduces stale writes but local storage has no cross-tab transaction isolation. Recovery text is read from the current page and never uploaded. It excludes sign-in inputs and does not restore selected files, checkboxes, numeric inputs or text after closing the tab. Abrupt termination or exhausted storage can lose unsaved work. The app cannot start offline without a previously loaded page or a running local preview server.

The separate identity service is unchanged. The HTTP client is tested with mocked responses only. It distinguishes rejected requests, ambiguous writes and accepted writes awaiting a successful workspace refresh. It suppresses concurrent submissions through its mutation methods and never retries a write automatically. Its guard is in memory. Server-side authorization, durable idempotency, job status reconciliation and secure sessions remain necessary before live use.
