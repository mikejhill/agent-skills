# ADR examples

Invented systems, people, and numbers. Copy the shape, never the content.

## Full: a cross-service decision

````markdown
---
type: decision
status: accepted
authority: normative
criticality: normal
review:
  status: unreviewed
extensions:
  decision_makers:
    - Sarah Chen (Backend Tech Lead)
    - Marcus Rivera (Staff Engineer)
  consulted:
    - James Wu (SRE Lead)
  informed:
    - Platform Team
  supersedes: []
---

# ADR-0015: Validate payments asynchronously through Amazon SQS

## Context and Problem Statement

The order service validates payments inside the HTTP request. At 2,000 orders
per hour, p99 latency is 850 ms, within the 1 s SLA. A load test at the 8,000
orders per hour projected for the autumn sale gave 2.4 s. The order and payment
services must stop sharing one request path before the sale, 12 weeks away.
Refunds are out of scope.

## Decision Drivers

1. Order creation p99 stays under 1 s at 8,000 orders per hour.
2. Card data stays inside the payment service's network boundary.
3. The change is in production within 12 weeks.
4. Nobody on the team has operated a message broker.

## Considered Options

1. Queue with Amazon SQS
2. Queue with self-managed RabbitMQ
3. Keep it synchronous and optimize

## Decision Outcome

Chosen option: "Queue with Amazon SQS", because it meets the latency driver (1)
and needs no broker operations within the deadline (3, 4). Messages carry an
order ID only, so card data does not move (2).

### Consequences

- **Good**: Order creation returns after one database write and one enqueue,
  measured at 120 ms p99 in the prototype.
- **Bad**: An order can show `pending` for up to 30 seconds, so the order page
  and the support tool need a new state.
- **Bad**: Validation can now fail after the customer has left. This needs a
  dead-letter queue, an alert, and an email path that do not exist today.

### Confirmation

A load test at 8,000 orders per hour gates the release. An alarm fires when the
dead-letter queue holds more than 10 messages for 5 minutes.

## Options Detail

### Queue with Amazon SQS

- **Good**: No broker to patch or fail over (3, 4).
- **Bad**: At-least-once delivery, so the consumer must be idempotent.

### Queue with self-managed RabbitMQ

- **Good**: Flexible routing if more consumers appear later.
- **Bad**: Cluster setup is estimated at 4 of the 12 weeks, by a team that has
  not run one (3, 4). Rejected for this reason.

### Keep it synchronous and optimize

- **Good**: No new failure mode.
- **Bad**: The best optimized load test still gave 1.8 s (1). Rejected.

## More Information

- **Related ADRs**: [ADR-0011: Isolate card data in the payment service](0011-isolate-card-data-in-the-payment-service.md)
- **Re-evaluate when**: volume passes 50,000 orders per hour, or a third
  service needs the same events.
- **References**: load test report in `docs/reference/load-test-autumn.md`
````

What makes it work: each driver can fail an option and does, the rejections cite measurements, and the bad consequences name work somebody now has to do.

## Post-hoc: rationale rebuilt from evidence

Frontmatter is the same, with only the original decision-makers listed.

````markdown
# ADR-0001: Use Python for backend services

## Context and Problem Statement

This record was written in February 2025. The decision dates from about June
2024, the month of the first commit (`a1b2c3d`). It is rebuilt from that
history, the first hiring post, and a conversation with David Okonkwo, who made
the choice. It covers all backend services, not the data notebooks.

## Decision Drivers

- A first version was due in 3 months (hiring post, July 2024).
- Both founders had used Python for years (David Okonkwo).
- Unknown: whether hiring was considered. No source mentions it.

## Considered Options

1. Python
2. Go. Discussed briefly, according to David Okonkwo. No written comparison
   exists, and he recalls familiarity as the reason against it.

## Decision Outcome

Chosen option: "Python", because the founders could ship in it at once. The
choice was made informally in the first week, without a structured evaluation.

### Consequences

- **Good**: The first release shipped in 10 weeks (tag `v0.1.0`).
- **Bad** (hindsight): 14 of the 60 production bugs filed in 2024 were type
  errors. The team added a type checker in January 2025.

## More Information

- **Re-evaluate when**: a service needs responses under 10 ms.
````

What makes it work: every driver has a source, the gap is labeled as unknown, and the lack of an evaluation is stated instead of hidden.
