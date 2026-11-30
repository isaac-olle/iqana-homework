# ADR-003: Keep workflow policy behind module ports

Status: Accepted

## Context

The workflow needs CSV readers, model calls and storage. Their implementations change independently of decisions about when to invoke them.

## Alternatives

- Call SDKs directly from use cases.
- Inject ports and implement adapters in infrastructure.

## Decision

Keep orchestration in application use cases, domain rules in their owning modules and concrete agents and I/O in infrastructure. Wire dependencies at startup.

## Consequences

- Model replies and storage can be substituted in tests.
- Changes to a port require coordinated changes to its adapters.
