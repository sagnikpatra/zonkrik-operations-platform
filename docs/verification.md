# Verification — 11 December 2026, Kolkata

## Current owner-access verification

The hosted owner dashboard and recovery button are now browser-verified. Nine native unit tests, 25 HTTP checks, five access-boundary checks and a controlled automatic watchdog recovery passed. See [owner access and runtime repair](owner-access.md). Earlier observations of an unavailable owner session are historical and superseded by this verification.

## Current deployment: Lenovo

The platform and collector have moved to enabled native services on Lenovo. The Windows collector is disabled and the Windows platform is stopped. Seven unit tests, 25 HTTP integration checks and six successive server-side collections passed after cutover. See [migration verification](lenovo-migration.md) and the `evidence/lenovo-*.json` artifacts for current deployment evidence. The Windows-based results below are retained historical steps, superseded by this native deployment.

## SSH repair and continuous live monitoring follow-up

PASS: six consecutive scheduled captures across 296.22 seconds, with capture gaps from 49.04 to 74.86 seconds and zero API observation errors. One transient SSH failure was recovered by the bounded retry. Both Lenovo and Homeserveer were covered in every sample; the collector incident resolved automatically. n8n readiness timed out in two samples and then resolved; the final three samples had all six checks healthy. The dashboard visibly displayed fresh service readings and resolved incidents.

The final image rebuild retained fresh monitoring, and all 25 HTTP integration checks passed, including separate-application recovery with the collected live history. Six collector/incident-store unit tests also passed. See `evidence/continuity-verification.json`, `evidence/live-monitor-verification.json` and [SSH reliability details](ssh-reliability.md).

These results establish a bounded continuous observation window, not unattended future availability. The Windows collector and Docker Desktop still require the PC to remain online. No production service, network configuration, key or host-verification policy was changed.

## Initial live monitoring investigation

An initial fresh SSH collection against the existing Zonkrik Lenovo server succeeded. Immich API ping, n8n readiness, Navidrome ping, Superapp systemd process state and the root-filesystem reserve check all returned healthy. This verifies those particular probes, not full application workflows.

Subsequent SSH collections timed out. Bounded checks of the known alternate routes also failed. The collector reports unavailable rather than reusing old health as current truth. No network settings or production services were changed to work around this. The platform keeps retrying at its normal collection interval and records the collector outage as a live incident. Consult the dashboard for current freshness; this document is a dated observation.

## Automated checks

- `python -m unittest test_store.py`: incident deduplication, acknowledgment, unknown-state behavior, resolution/reopening, live/lab isolation, stale data, sample deduplication and reconnect persistence.
- `python verify.py`: HTTP integration checks including controlled failures and separate-process recovery. Read the JSON artifact for each assertion.
- `python verify_restart.py`: actual container restart with an open acknowledged lab incident. Verifies incident, acknowledgment, scenario, audit, receipt and job persistence, followed by incident resolution.

The restart and recovery exercises affect only this platform. Remote CI, Windows reboot/login startup and production application disaster recovery are distinct checks and must not be inferred from these results.

A Windows sign-in task named `Zonkrik Operations Collector` is registered using `pythonw.exe` directly. A PowerShell script launcher was blocked by the existing execution policy and was replaced without changing that policy. Task registration and manual task launch are checked; actual sign-out/sign-in has not been performed. Docker container restart policy is configured, but Docker Desktop must itself be running; this is not a PC-off server monitor.

## Security boundary

The collector uses the existing authorized non-root SSH identity. It only runs a fixed read-only script and exports allowlisted health metadata. Existing credentials and addresses stay under the ignored runtime directory. The console has no SSH keys, Docker socket, server control endpoints or arbitrary target/command input.

All access remains loopback/local. This is an owner-operated console, not a publicly exposed multi-user service. Authentication and deployment hardening are required before public hosting.
