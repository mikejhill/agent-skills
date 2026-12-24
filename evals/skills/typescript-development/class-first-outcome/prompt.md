---
kind: outcome
runs: 3
max_turns: 25
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write]
---
This TypeScript package is empty so far. Add the source for its one feature: read a CSV file of orders with the columns customer, amount, and status, skip cancelled orders, and return the total amount per customer. A malformed row must fail with an error that names the line. No command line is needed, only code that other code can import. Do not add configuration files or tests, and do not run anything; just write the source files under src.
