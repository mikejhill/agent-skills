# Incident 2026-11-24: checkout outage

- 14:02 deploy of payments-api v4.12 starts
- 14:09 error rate on /checkout rises from 0.2% to 31%
- 14:15 on-call paged; rollback started 14:21
- 14:34 error rate back under 0.5%
- Cause: connection pool size dropped from 50 to 5 by a config default change
- Impact: 32 minutes, about 4,100 failed checkouts
- Actions: pin pool size in config (owner: platform, due 2026-12-05); add a canary stage (owner: release, due 2026-12-19)
