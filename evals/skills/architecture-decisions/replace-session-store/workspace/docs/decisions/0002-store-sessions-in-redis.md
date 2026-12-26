# 2. Store sessions in Redis

Status: Accepted

## Context

Sessions are read on every request. We expected 500 requests per second in the first year.

## Decision

We keep sessions in Redis with a 24-hour expiry. We rejected Postgres because we expected the session reads to compete with order traffic.

## Consequences

Session reads do not touch the database. We run a second data store.
