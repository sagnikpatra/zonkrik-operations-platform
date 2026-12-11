# Changelog

## 0.3.1 — 2026-12-11

- Added owner sign-in guidance using the existing Superapp account flow; protected APIs retain the owner-only gate.
- Restored an unresponsive process and added main-loop readiness/watchdog notifications, request socket timeouts and independent liveness.
- Verified the hosted owner dashboard and recovery control in-browser.
- Passed nine native unit tests, 25 integration checks, five access-boundary checks and a controlled automatic watchdog recovery preserving committed data.
- Published Superapp diary 2026.12.11.16.

## 0.3.0 — 2026-12-11

- Migrated every database table and retained recovery artifacts to Lenovo internal storage.
- Added distinct enabled native systemd units for the platform and local collector, preserving the unrelated existing operations snapshot service.
- Disabled the Windows collector and stopped the Windows platform; verified native collection and application recovery afterward.
- Mounted the console under the existing Superapp owner gate with a scoped TLS-verified tunnel route; anonymous and non-owner requests are denied.
- Verified seven native unit tests, 25 native HTTP checks, service restarts and six scheduled native collections. Published Superapp diary 2026.12.11.13.

## 0.2.1 — 2026-12-11

- Hardened SSH collection with keepalives, remote/client deadlines, a bounded retry and transport-phase diagnostics.
- Kept a fixed 60-second cadence and isolated pending filenames.
- Added read-only Homeserveer telemetry through the existing trusted Lenovo SSH hop; private connection details remain in ignored configuration.
- Added a verifier observing scheduled timestamps, API freshness and incident resolution across repeated collections.

## 0.2.0 — 2026-12-11

- Added bounded read-only SSH monitoring of five real Zonkrik health/resource checks.
- Added stale telemetry handling, persistent samples, deduplicated incidents, acknowledgment and automatic resolution.
- Persisted audit events, lab scenario and recovery receipts.
- Recovery now verifies all platform tables and starts a separate read-only application from the restored database, checking HTTP reads, write denial and process cleanup.
- Verified actual container restart persistence; documented real collector reachability failure honestly.

## 0.1.0 — 2026-12-11

- Added standalone operations demo and loopback Docker Compose deployment.
- Added controlled disk reserve, dependency timeout and unavailable worker scenarios.
- Added separate readiness and liveness routes and an event journal.
- Added SQLite online snapshot and isolated recovery, WAL canary, integrity, hash and application read verification.
- Added incident studies, existing-system inventory, recovery runbook and reviewer walkthrough.
- Added local integration verification and a GitHub Actions workflow; remote CI execution remains unverified.
