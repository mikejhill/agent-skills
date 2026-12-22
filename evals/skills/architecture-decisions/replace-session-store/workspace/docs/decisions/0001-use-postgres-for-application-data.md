# 1. Use Postgres for application data

Status: Accepted

## Context

The shop needs transactions across orders and stock.

## Decision

We use one Postgres 16 database.

## Consequences

Backups and monitoring cover one system. Schema changes need a migration.
