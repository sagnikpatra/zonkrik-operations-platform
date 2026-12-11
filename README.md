# ZONKRIK Operations Platform

[![Verify operations demo](https://github.com/sagnikpatra/zonkrik-operations-platform/actions/workflows/verify.yml/badge.svg)](https://github.com/sagnikpatra/zonkrik-operations-platform/actions/workflows/verify.yml)

**Recruiter review:** [walkthrough](docs/reviewer-guide.md) · [incident case studies](docs/incidents.md) · [measured results and limits](docs/verification-results.md) · [MIT license](LICENSE)

Six real checks across two home servers, persistent SQLite incidents, and WAL-aware recovery that starts a separate read-only app and verifies its HTTP data. Nine unit tests and 25 HTTP assertions passed in the documented native verification. A controlled stalled-process test recovered through systemd in 45.43 seconds.

![Actual owner dashboard](docs/images/dashboard.jpg)
![Actual separate-application recovery receipt](docs/images/recovery.jpg)


The deployed console requires an owner session. The public demo is the runnable local copy below, using synthetic lab data until you configure your own collector. Credentials and raw runtime evidence are excluded.

A private operations console with real Zonkrik service checks, persistent incidents and verified recovery into a separate application process. Includes controlled lab faults for reproducible demonstrations. Developed with AI assistance.

**Running on Lenovo:** https://app.zonkrik.com/operations/ using an existing Superapp owner session. The app and collector are enabled native systemd services with all runtime data on Lenovo's internal disk. The Windows collector task is disabled and the Windows platform container is stopped. See [Lenovo migration verification](docs/lenovo-migration.md).

**Audience:** technical support, automation and junior backend reviewers. **Primary workflow:** reproduce a failure, inspect its effect, recover and examine the evidence.

## Run a local development copy

Requires Docker Desktop with Linux containers and Compose:

```sh
docker compose up -d --build
```

Open http://127.0.0.1:8788. Review live check freshness and incident history. The lab workbench is separate: select a scenario and submit a sample job. Reset to Healthy service and run application recovery. The receipt contains measured results, not preset success metrics.

Alternatively, with Python 3.12 or later and no packages:

```sh
python app.py
```

Do not run both on the same port. Local Python stores synthetic data under `runtime/`; Docker uses a project-specific named volume. Stop containers with `docker compose down`; this preserves the demo data.

## Verify it

With the demo running, in another terminal:

```sh
python verify.py
```

The integration suite verifies fault response codes, record preservation, readiness versus liveness, request guards, all-table recovery, separate application startup, recovered HTTP reads, write denial and child cleanup. It writes `evidence/latest-verification.json` and returns a nonzero exit on failure. Each drill adds one synthetic canary record. CI runs the same suite on pushes and pull requests.

```sh
python -m unittest test_store.py
python verify_restart.py
```

The restart verifier requires Docker Compose. It creates and acknowledges a lab incident, actually restarts the platform container, verifies durable state and then resolves the lab incident. It never restarts a monitored production service.

## Real service monitoring

The host-side `collector.py` executes the fixed, read-only `remote_probe.py` over SSH using existing trusted host keys. No sudo or new server installation is required. Six checks cover Immich ping, n8n readiness, Navidrome ping, Superapp process state, root-filesystem reserve and Homeserveer host identity/free-space telemetry through the existing trusted Lenovo hop. Their coverage is labeled: a ping is not a signed-in workflow and process state is not readiness. Manga, document import and media workloads are not probed.

Copy `collector.example.json` to `runtime/collector.json` and supply your existing SSH paths/destination privately. Never commit that file. Start:

```sh
python collector.py --config runtime/collector.json
```

On Windows, the configured sign-in task launches `pythonw.exe` directly without changing PowerShell execution policy. `start-collector.cmd` is a manual alternative; use one launcher at a time. Collection starts on a 60-second cadence. Each SSH attempt has a six-second connection timeout, keepalives, an 18-second remote deadline and a 26-second client deadline; one failed attempt is retried after one second. No cycle overlaps the next. Reports include transport phase, attempt count and duration, without storing raw SSH debug output. Docker mounts only the report directory read-only; keys never enter the container. Ingestion runs every ten seconds, deduplicates samples and marks readings unknown after 150 seconds or a collector error. A collector outage opens its own incident; unknown service data cannot clear a known service failure. See [verification notes](docs/verification.md) for live results and startup limits.

Observe six consecutive scheduled collections without triggering additional probes:

```sh
python verify_continuity.py --samples 6 --timeout 450
```

The verifier checks new timestamps, fresh API ingestion, successful transport, coverage of both servers, collector-incident resolution and gaps no greater than 90 seconds. An application can report unhealthy while the monitoring transport passes. The report records every service state and retry.

Check samples, incidents, acknowledgments, audit events, lab scenario and recovery receipts are stored in SQLite, surviving container restarts. Incidents open on a failed check, deduplicate while open and resolve on a fresh healthy check. Live and lab scopes cannot resolve each other. The dashboard displays the latest 100 incidents and 200 checks via its APIs; the database retains older history. Retention and database growth must be configured before long-term use.

## Architecture

```mermaid
flowchart LR
    Host[Private host SSH collector] --> Feed[Read only telemetry feed]
    Feed --> API[Python HTTP API]
    Browser[Local dashboard] --> API
    Verify[Integration verifier] --> API
    API --> Gates[Controlled scenario gates]
    Gates --> DB[(SQLite WAL database)]
    DB --> Snapshot[Online backup snapshot]
    Snapshot --> Restore[(Separate restored database)]
    Restore --> Checks[Integrity, SHA256, rows and canary]
    Checks --> Receipt[JSON recovery receipt]
    Restore --> Child[Separate read only application process]
    Child --> Read[HTTP checks of jobs, incidents and instance identity]
```

The console uses one persistent database. Recovery temporarily starts a second interpreter bound to an automatically allocated loopback port and stops it after verification. This is not high availability or a distributed control plane. The dashboard refreshes every five seconds. Live host free space comes from the SSH collector; lab free space is separate. There are no production credentials or shell execution endpoints in the dashboard container.

## What was reused and what was built

Existing Zonkrik work supplied the patterns: unavailable telemetry must stay unavailable, storage reserve gates reject work, online database snapshots preserve committed WAL data, and backup receipts must contain verification evidence. This repository is a new sanitized implementation, not a copy of the private Superapp or a claim that all production services have been restored.

See [existing system inventory](docs/existing-system.md), [incident case studies](docs/incidents.md), [recovery runbook](docs/recovery.md) and [reviewer walkthrough](docs/reviewer-guide.md).

## Recovery guarantees and limits

The drill creates a committed canary while a WAL connection remains open, takes a SQLite online backup, detects an unusable isolated target, restores it, compares file hashes and all six application tables, and runs `integrity_check`. It starts a separate read-only application process from the restored database and checks jobs, incidents, process identity and mutation denial over HTTP. The child is terminated and reaped after verification.

The source database is never replaced. The drill measures platform recovery on the same Docker host, including real monitoring history and synthetic lab jobs. It does not restore Immich, n8n, Navidrome, production media, encryption keys or a whole server. It establishes no production RPO or cross-host RTO. Each drill retains two database files; retention is not yet automated. Receipts, scenarios, events and records persist across restarts.

## Security and deployment scope

The standalone development server must remain on loopback. Compose runs as a non-root user, drops capabilities and uses a read-only root filesystem. Mutations require a custom request header and reject mismatched browser origins; these controls are not authentication against local users.

The deployed Lenovo process is also loopback-only and runs as a dedicated user that cannot read the peer key or write the telemetry feed. Nginx and a scoped Cloudflare path route expose the dashboard and its APIs behind the existing Superapp owner-session check. Rejected dashboard navigation shows an owner sign-in form using the existing Superapp login endpoint. Only that form and its static assets are public; protected API reads and mutations still return 401/403 when access is missing. Cookies are stripped before requests reach the operations process. The native process has CPU/memory/task limits and write access only to its own data directory. Public origin TLS verification remains enabled.

The service now uses systemd readiness notifications and a 45-second watchdog renewed only by a progressing request loop with an available application lock. A controlled process pause was automatically recovered in 45.43 seconds without losing committed jobs, incidents or receipts. See [owner access and runtime verification](docs/owner-access.md).

## CV wording

> Developed an AI-assisted operations platform monitoring six health/resource checks across two home servers over SSH, with persistent incidents, bounded transport retries, restart-tested history, and automated database recovery into a separately verified read-only application process.

Keep this under personal projects. Discuss the measured results in the evidence receipt with their scope. No uptime, user-count or time-saving claims are implied.

## Project status

Version 0.3.1 runs privately on Lenovo and no longer depends on Windows or Docker Desktop. A public repository has not been created. Existing server applications remain separate; the earlier lightweight operations snapshot service was preserved under its original name. Nine native unit tests, 25 native HTTP checks, five access-boundary checks and a controlled watchdog recovery passed. The hosted owner dashboard and recovery control were browser-verified. Physical PC shutdown and Lenovo reboot remain untested; enablement, service restarts and Windows-component shutdown are verified.
