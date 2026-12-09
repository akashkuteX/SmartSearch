# Architecture Decision Records

## ADR-001: PostgreSQL and OpenSearch

Status: Accepted

Decision:
Use PostgreSQL as the authoritative database and
OpenSearch as the search-optimized projection.

Rationale:
Separate transactional data management from specialized
keyword and semantic retrieval.

Tradeoffs:
Data duplication, eventual consistency, and additional
infrastructure complexity.

## ADR-002: Apache Kafka

Status: Accepted

Decision:
Use Kafka instead of Redis Streams for event streaming.

Rationale:
Explore partitions, consumer groups, offset management,
event replay, and distributed event processing.

Tradeoffs:
Higher memory consumption and operational complexity.

## ADR-003: Transactional Outbox

Status: Accepted

Decision:
Persist product changes and outbox events in the same
PostgreSQL transaction.

Rationale:
Avoid lost events caused by independent database writes
and Kafka publishing.

Tradeoffs:
Asynchronous propagation and possible duplicate delivery.

## ADR-004: Multi-Tier Query Caching

Status: Accepted

Decision:
Use in-memory, Redis, and semantic query caches.

Rationale:
Reduce repeated query enrichment and LLM inference.

Tradeoffs:
Cache invalidation, memory consumption, and semantic
constraint validation.

## ADR-005: Local-First Infrastructure

Status: Accepted

Decision:
Use Docker Compose and locally hosted models.

Rationale:
Enable hands-on development without cloud expenses.

Tradeoffs:
Limited scalability and no production high availability.

## ADR-006: Modular Backend

Status: Accepted

Decision:
Begin with a modular FastAPI application and separate
background workers instead of independent microservices.

Rationale:
Maintain clear component boundaries while minimizing
deployment and debugging complexity.

Tradeoffs:
Some modules share an application lifecycle and cannot
initially be deployed independently.
