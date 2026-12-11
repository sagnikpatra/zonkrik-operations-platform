# Owner access and runtime repair — 11 December 2026

## Findings

The earlier Chrome session was refused by the existing owner check, including the pre-existing Local AI owner page. Role records distinguish owner and regular accounts; no role was changed to bypass the restriction.

The available in-app browser session passed the owner gate, but its request then timed out against the Operations process. A direct loopback connection also completed TCP setup without receiving an HTTP response. The listening socket had queued requests and the process was still marked active. The exact internal cause of the stalled interpreter was not recovered; it is not described as a proven database deadlock.

## Changes

- Rejected navigation to `/operations/` shows a usable owner sign-in page instead of a bare 403. It uses the existing Superapp login endpoint and verifies protected API access before redirecting. Passwords are cleared from the form after the request and are not stored by this project.
- Only the sign-in HTML and its fixed script/style paths are public. Dashboard assets, API reads and API mutations retain the existing owner-session gate. Invalid or regular sessions are not promoted.
- Restarted the unresponsive Operations service after preserving source/config rollback copies and a consistent database backup.
- Added systemd readiness and a watchdog renewed only by the main request loop when the application lock is available. A stalled request loop or a stuck application lock cannot be hidden by a separate heartbeat thread.
- Added socket timeouts, a bounded listen backlog and a liveness route independent of the application lock. Recovery child processes cannot renew the parent service watchdog.

## Verification

The existing owner browser session opened the hosted dashboard, displayed fresh healthy checks for both servers, and successfully used the public recovery button. The receipt verified a separate read-only application process, restored rows, incident data, write denial and child cleanup.

Five nginx access-boundary assertions passed: the anonymous dashboard received the sign-in page, anonymous status/recovery APIs were refused, an invalid session cookie was refused, and the fixed sign-in script was available.

Nine native unit tests and all 25 native integration checks passed. A deliberate SIGSTOP of only the Operations process triggered systemd replacement in 45.43 seconds; committed jobs, incident IDs and recovery receipts survived, database integrity remained `ok` and fresh monitoring resumed. The Windows platform and collector remain stopped/disabled.

Evidence files: `evidence/owner-access-watchdog.json`, `evidence/owner-access-boundaries.json` and `evidence/owner-access-regression.json`. Superapp release `2026.12.11.16` records this repair.

Existing recorded history was retained. Monitoring samples not ingested during the earlier stalled-process interval were not reconstructed or invented. A watchdog reduces recovery time for future hangs; it does not establish indefinite availability.
