# Incident case studies

Each study separates evidence from inference. The lab reproduces operational behavior; it does not recreate hardware contention, network faults or a production outage.

## Historical incident: monitoring transport unavailable

On 11 December 2026, the new read-only collector initially obtained healthy results from five Lenovo probes. Subsequent SSH collections failed or exceeded the 18-second collection deadline. The known alternate network routes also failed bounded SSH checks. Root cause was not established; transport failure alone does not establish that the monitored applications are down.

The platform opened one persistent live collector incident, deduplicated repeated failures and displayed the service results as unknown. This incident and its history were included in the application database recovery and actual container-restart tests. The collector continues retrying; no production service or network configuration was changed. Fresh successful collection is required to resolve the collector incident automatically.

## 1. Backup work competing with application workloads

**Historical context:** December 2026 backup offload. The saved release record says backup processing moved to the larger server while file serving remained on the smaller node. Local backup jobs on the smaller node were masked. The final receipt reported no local backup processes and verified backup artifacts.

**Problem:** backup compression, verification and scheduled processing compete for limited server resources. Moving processing does not eliminate source/destination I/O or unrelated music-worker load.

**Investigation and response:** inspect job ownership and overlapping work; separate processing placement from file placement; retain rollback/configuration; verify consistent database copies, encryption round trips and replicas before allowing maintenance to depend on the new receipt.

**Observed result:** the December 6 saved evidence records successful database/replica/restore checks. No sustained performance improvement percentage or complete resolution of disk contention is claimed.

**Lab reproduction:** select Disk reserve gate, submit work and observe HTTP 507. Existing records remain readable. This models admission control; it does not fill the host disk. Reset to Healthy service and retry.

**Lesson:** protecting existing work and checking recoverability matters more than counting a scheduled backup as success.

## 2. Dependency failure must not masquerade as health

**Historical source pattern:** the inspected telemetry collector uses bounded peer calls, catches connection/parse failures and writes an unavailable result rather than invented healthy readings. This is a source-backed design study, not a separately verified historical outage postmortem.

**Failure mode:** a process can respond while an upstream dependency prevents useful work. Reporting only HTTP process liveness hides that distinction.

**Lab reproduction:** select Dependency timeout. A job returns HTTP 504, readiness returns 503 and liveness remains 200. Records remain unchanged. No real upstream call or network delay occurs.

**Diagnostic sequence:** compare liveness with readiness, inspect the active scenario and rejected-job journal entry, check record count, restore the dependency state, retry the workflow.

**Verification:** the integration suite checks the three routes and record preservation, then verifies healthy job acceptance. The lesson is explicit degraded state and bounded failure reporting; retry/backoff and real upstream probes are future work.

## 3. A backup file is not proof of recovery

**Historical foundation:** the inspected backup test holds a WAL connection open, verifies committed data in the snapshot and checks that the source was not altered. The December 6 final receipt also records archive and restored-database checks.

**Failure mode:** copying only the main file from an active WAL database can omit committed transactions. A file existing on disk does not prove the application can read its data.

**Lab exercise:** run recovery. The application commits a unique canary, takes an online SQLite backup, deliberately creates an unusable database in a unique restore directory and confirms it is invalid. It replaces only that target with the snapshot, checks integrity, file hashes and logical rows, and serves the restored records through an HTTP route.

**Verification:** inspect the generated receipt and integration report for the canary, matching hashes, row equivalence, damaged-target detection and successful restored HTTP read. Duration is measured for this small local drill only.

**Limits:** this does not test source-disk loss, decryption keys, separate hardware, document attachments or full-machine restoration. Those require a separate production recovery exercise.
