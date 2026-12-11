# Three minute reviewer walkthrough

1. Start the demo with `docker compose up -d --build` and open the local dashboard.
2. Show live service freshness and the coverage of each probe. If the collector is unavailable, explain why last-known readings are unknown. Inspect a persistent incident and its acknowledgment/resolution lifecycle.
3. Select Disk reserve gate and submit another job. Explain HTTP 507 and admission control; the host disk is untouched.
4. Select Dependency timeout. Explain why readiness fails while process liveness remains available.
5. Reset the lab to Healthy service and run recovery. Show the canary, all-table match, separate parent/child PIDs, HTTP verification and child cleanup in the receipt.
6. Run `python verify.py` and `python verify_restart.py`. Open the saved evidence and walk through one historical case study and its limits.

## Interview questions to prepare

- Why use SQLite's online backup API with WAL?
- What does a matching file hash prove, and what does it not prove?
- How do readiness and liveness differ?
- Why is the demo bound to loopback? What needs to change for public hosting?
- Why does this drill not establish whole-server disaster recovery or production RTO?
- What did you direct, investigate and verify yourself, and where did AI assist implementation?

## Honest project description

This is an AI-assisted personal project grounded in an operated home server environment. It is not professional engineering tenure or evidence of enterprise traffic. Production incident reports and lab simulations are labeled separately. No invented performance improvements are used.
