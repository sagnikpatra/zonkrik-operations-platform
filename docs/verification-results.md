# Verified results — 11 December 2026

Sanitized results from an AI-assisted personal home-lab project. Raw operational receipts remain private.

| Check | Observed result |
| --- | --- |
| Native unit suite | 9 passed |
| Native HTTP integration | 25 assertions passed |
| Hosted nginx owner boundary | 5 assertions passed |
| Monitoring after Lenovo migration | 6 successive scheduled server-side collections covering both servers |
| Separate application recovery | WAL-aware backup; all six tables compared; integrity and hashes checked; recovered HTTP data matched; writes denied; child stopped |
| Controlled process stall | systemd replaced the Operations process in 45.43 seconds; committed history preserved; fresh monitoring resumed |
| Owner browser | Dashboard, fresh checks, sample job and hosted recovery verified |

Windows monitoring processes were stopped during native-server acceptance. Physical PC shutdown, Lenovo reboot, indefinite uptime and production-service disaster recovery were not tested. Health pings do not establish complete signed-in workflow health. Recovery covers this platform's database, not monitored applications' databases.

Earlier documents retain historical observations. This summary and the owner-access case study describe the latest verification. CI produces its own recovery receipt.
