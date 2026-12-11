# Backup and recovery runbook

## Preconditions

Run the isolated demo locally. Confirm `/api/live` responds and `/api/jobs` returns synthetic records. No production backups or keys are needed.

## Exercise

1. Return the scenario to Healthy service.
2. Click Run recovery drill, or POST `{}` to `/api/recovery` with header `X-Ops-Demo: 1`.
3. Inspect the JSON receipt. Require `passed`, `rows_match`, `committed_wal_canary_found`, `source_unchanged_by_restore`, `application_read_verified` and `damaged_target_detected` to be true; `integrity_check` must be `ok` and both file hashes must match.
4. Require `all_platform_tables_match` and every boolean under `recovered_application` to be true. This records a fresh read-only interpreter, successful HTTP reads of jobs and incidents, write denial and child cleanup. The parent and child PIDs must differ.
5. GET `/api/recovered-jobs` and inspect the restored records.
6. Run `python verify.py` to record the integration result under `evidence/`.

Snapshots, restored databases and per-run receipts are under `/data/drills/<run id>` in Docker or `runtime/drills/<run id>` with Python. No route accepts filesystem paths or arbitrary commands.

## Failure handling

A failed check must not be represented as successful recovery. Preserve the drill directory and inspect the report/container logs. Keep the source service running; do not overwrite its database. A new drill uses a unique target. For filesystem, database or server errors that prevent receipt generation, inspect the failing HTTP request and logs; there is no success receipt.

## Interpretation

`duration_seconds` covers snapshot creation, target damage detection, restore, separate application startup, HTTP verification and child shutdown. The database contains real monitoring history and synthetic lab jobs. It is not a production workload RTO. The snapshot preserves committed state at capture, with requests serialized during the drill. This is not a concurrent write load benchmark or a scheduler with a proven RPO.

## Next production exercise

Separately authorize and prepare a bounded offline restore using an actual backup in isolated storage; validate configuration/keys, database and attachments, then boot a separate application instance. Establish service-specific RPO/RTO only after measuring that workflow. This repository does not make those claims.
