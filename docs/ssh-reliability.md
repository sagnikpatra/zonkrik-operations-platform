# SSH collection reliability — 11 December 2026

## Confirmed failure mechanism

The first collector imposed an 18-second deadline on the entire SSH session and discarded transport detail. During diagnosis, direct TCP banners and pinned-key SSH authentication succeeded against the existing servers. Lenovo was under substantial load (load average about 54 initially). A later successful scheduled collection took 21.14 seconds overall, beyond the old deadline. Intermittent SSH negotiation failures and application readiness timeouts were observed separately.

This establishes an overly tight collector timeout and inadequate handling of transient SSH failures. It does not establish a particular server-side SSH daemon, disk or network root cause. A bounded attempt to read additional server diagnostics timed out; that attempt was not treated as successful evidence.

## Implemented repair

- Preserve strict host-key checking and the existing keys.
- Explicit non-interactive SSH with one connection attempt, six-second connection timeout and bounded keepalives.
- Eighteen-second remote command limit, two-second kill grace and 26-second outer client deadline.
- Retry one failed attempt after one second. No unbounded retry loop or overlapping collection cycles.
- Start collection on a 60-second cadence rather than sleeping 60 seconds after each completed check.
- Record transport phase, attempts, duration and sanitized error categories. Raw SSH debug logs and private connection details are not published.
- Probe Homeserveer using the already-authorized peer identity on Lenovo. No new SSH access, firewall changes, service restarts or production software installation.

## Verification

`verify_continuity.py` observes the existing scheduled collector and the platform API; it does not generate additional SSH probes. It requires six new captures, successful transport, fresh API ingestion, checks for both servers, automatic collector-incident resolution and capture gaps of no more than 90 seconds. Read `evidence/continuity-verification.json` for the recorded result, timestamps, retry count and every service state.

Recorded result: PASS. Six scheduled captures spanned 296.22 seconds. Gaps were 67.69, 49.04, 74.86, 54.13 and 50.50 seconds. There were no API errors and one recovered SSH retry. All six checks were healthy in the final three captures. The collector remained running through the final platform image rebuild; fresh readings and application recovery were rechecked afterward.

An unhealthy n8n readiness result is an application-health observation, not a failed SSH transport. Likewise, a healthy ping does not verify a signed-in application workflow. The observation window is bounded and cannot certify future availability, PC reboot behavior or continuous operation while this Windows collector is offline.
