---
type: llm
focus: {source: file, path: docs/decisions/0003-store-sessions-in-postgres.md}
weight: 2
---
A decision record for moving web sessions from Redis to Postgres. The only facts available were: an expected load of 500 requests per second in the first year (from record 0002), requests counted at the load balancer, a measured peak of 40 requests per second in November 2026, two pages for Redis running out of memory, a 24-hour session expiry, an existing Postgres 16 database, and the code in app/sessions.py.

PASS only if all of these hold:

- It uses the measured peak (40 requests per second), and not only a statement that traffic was low.
- It considers at least one real alternative besides Postgres, such as keeping Redis and fixing its memory settings, and gives a specific reason against it.
- It names at least one specific downside of storing sessions in Postgres, such as expiry that now needs a cleanup job, or extra reads and writes on the shared database.
- It states no invented measurement, date, or person as fact. Estimates labeled as estimates are fine, and so are numbers proposed as future thresholds or settings.
