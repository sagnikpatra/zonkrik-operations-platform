# Lenovo migration — 11 December 2026

## Result

The Operations Platform and collector now run on Lenovo. Open https://app.zonkrik.com/operations/ after signing into the Superapp with an owner account.

| Component | Deployed location or unit |
|---|---|
| Application source | `/opt/zonkrik-operations` |
| Platform service | `zonkrik-operations-platform.service` |
| Collector service | `zonkrik-operations-platform-collector.service` |
| Application data | `/var/lib/zonkrik-operations` |
| Read-only telemetry feed for the app | `/var/lib/zonkrik-operations-monitor` |
| Private connection configuration | `/etc/zonkrik-operations/collector.json` |

All source, database and feed paths were verified on Lenovo's internal ext4 logical volume. The collector runs locally for Lenovo checks and uses the existing trusted Lenovo-to-Homeserveer SSH hop. No Windows SSH key, Docker socket or PC filesystem is required. The unrelated pre-existing lightweight `zonkrik-operations.service` was detected by the deployment guard and left untouched.

## Data preservation

The Windows collector was disabled and stopped, and the Windows platform container was stopped. A temporary helper took a consistent SQLite backup from the preserved Docker volume. The import verified both the snapshot hash and logical equality of all six tables before starting the native platform:

| Table | Imported records |
|---|---:|
| jobs | 59 |
| audit | 78 |
| checks | 164 |
| incidents | 14 |
| receipts | 7 |
| settings | 4 |

Existing drill artifacts were retained. The original Docker volume and migration snapshot remain available for rollback; the source was not deleted.

## Verification

- Both new units are active, enabled for boot and configured to restart on failure. Both were actually restarted and fresh monitoring resumed.
- Seven unit tests passed on Lenovo's Python 3.14 runtime.
- All 25 native HTTP integration assertions passed, including a fresh application recovery process, restored data reads, mutation refusal and process cleanup.
- Six consecutive captures passed the server-side continuity verifier with the Windows collector disabled and the Windows container stopped. Every sample identified the collector host as `zonkrik-lenovo` and transport mode as `local`. No API errors were recorded; the final sample had all six checks healthy.
- The platform listens only on `127.0.0.1:8788`. Its restricted account cannot read the peer key or write the feed directory.
- Initial anonymous HTTPS access returned 401 and a session without owner access received 403. The follow-up [owner-access repair](owner-access.md) adds a sign-in page while keeping protected APIs restricted; an actual owner dashboard render and hosted recovery control are now verified.
- The scoped tunnel rule preserves all unrelated ingress entries and keeps origin certificate verification enabled. Superapp release `2026.12.11.13` records the migration.

Evidence: `evidence/lenovo-continuity-verification.json`, `evidence/lenovo-integration-verification.json` and `evidence/lenovo-unit-tests.json`.

This verifies PC-independent runtime with the Windows components shut down. A physical PC power-off and a Lenovo reboot were not performed. Availability still depends on Lenovo, Homeserveer, their network and the existing Superapp owner authentication service.

## Maintenance and rollback

Restart only the two named platform units when maintaining this project. Keep private configuration and existing peer credentials separate from published source. Deployment source/config backups and the import receipt are retained in the private migration workspace and server installation rollback directory.

If rollback is needed, preserve the current native database with the SQLite backup API first. Recheck current nginx and tunnel configuration before restoring anything, because other server changes may have occurred. Disable only the two new units and revert only this scoped route; restore the preserved Windows platform/collector only as an explicit rollback. Never replay an old complete tunnel configuration over unrelated newer routes.
