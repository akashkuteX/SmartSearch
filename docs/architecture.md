# SmartSearch — System Architecture

## 1. Overview

SmartSearch is a local-first AI-powered e-commerce search
engine combining keyword search, semantic retrieval,
query enrichment, caching, and personalized ranking.

## 2. Design Goals

- Support natural language product search.
- Combine lexical and semantic retrieval.
- Respect explicit user search constraints.
- Reduce repeated LLM inference through caching.
- Support event-driven catalog synchronization.
- Provide personalized product ranking.
- Run entirely on local, free infrastructure.

## 3. Scale Targets

| Metric | Production scenario | Local target |
|---|---:|---:|
| Products | 10 million | 10,000 |
| Average search RPS | 579 | - |
| Peak search RPS | 2,895 | 50 |
| Embedding dimensions | 1,536 | 384 |

Local performance targets:

- Non-LLM search P99 latency below 1 second.
- Query cache hit latency below 20 ms.
- Measure retrieval relevance and cache effectiveness.

These are targets, not measured results.

## 4. High-Level Architecture

```mermaid
flowchart TD
    UI[Next.js Frontend] --> API[FastAPI]
    API --> L1[L1 In-Memory Cache]
    L1 -->|Miss| L2[Redis L2 Cache]
    L2 -->|Miss| SC[Semantic Query Cache]
    SC -->|Miss| QP[Baseline Query Processor]

    L1 -->|Hit| SP[Validated Search Plan]
    L2 -->|Hit| SP
    SC -->|Validated Hit| SP
    QP --> SP
    QP --> RQ[RQ Background Jobs]
    RQ --> LLM[Ollama Enrichment]

    SP --> OS[OpenSearch Hybrid Retrieval]
    OS --> PG[PostgreSQL Candidate Validation]
    PG --> RR[Personalized Reranking]
    RR --> UI

    API --> K[Kafka Search Events]
    K --> ST[Trending Query Consumer]
    ST --> RQ
    LLM --> CW[Version-Aware Cache Writer]
    CW --> L2
    CW --> SC
```

## 5. Technology Stack

| Component | Technology |
|---|---|
| Backend | FastAPI |
| Frontend | Next.js and TypeScript |
| Authoritative database | PostgreSQL |
| Keyword retrieval | OpenSearch BM25 |
| Vector retrieval | OpenSearch HNSW |
| Embeddings | Sentence Transformers |
| Event streaming | Apache Kafka |
| Background jobs | RQ |
| Distributed cache | Redis |
| In-memory cache | cachetools |
| Batch processing | Polars and Parquet |
| Local LLM | Ollama |
| Infrastructure | Docker Compose |
| Testing | pytest and Locust |

## 6. Catalog Synchronization

```mermaid
flowchart TD
    A[Product Update] --> B[PostgreSQL Transaction]
    B --> C[Products Table]
    B --> D[Outbox Events Table]
    D --> E[Outbox Publisher]
    E --> F[Kafka Product Events]
    F --> G[Idempotent Index Consumer]
    G --> H[OpenSearch]
```

PostgreSQL is the authoritative source of product data.

OpenSearch maintains a derived, search-optimized index.

Product updates and outbox events are committed in the
same PostgreSQL transaction.

The outbox publisher sends events asynchronously to Kafka.

Consumers must handle duplicate events and reject stale
product versions.

Search results are batch-validated against PostgreSQL
when current price and inventory correctness is required.

## 7. Query Processing

The query processor extracts:

- Product intent.
- Brand and category.
- Price constraints.
- Product attributes.
- Semantic search terms.

LLM-generated search plans must be validated before use.

Explicit user constraints must not be overridden by
query expansion or personalized ranking.

## 8. Hybrid Retrieval

Keyword retrieval uses BM25.

Semantic retrieval uses dense embeddings and HNSW.

The retrieval results are combined and ranked.

Structured filters enforce product constraints.

## 9. Multi-Tier Caching

### L1 Cache

Process-local cache for frequently accessed search plans.

### L2 Cache

Redis-backed distributed exact-query cache.

### Semantic Cache

Vector-based retrieval of previously enriched search plans.

Semantic cache hits require compatible structured constraints.

Cache search plans rather than stale product results.

Use version-aware and quality-aware cache writes to
prevent lower-quality enrichment from overwriting
higher-quality results.

## 10. Offline and Near-Real-Time Processing

### Batch Layer

- Aggregate historical search events.
- Identify frequently searched queries.
- Perform comprehensive query enrichment.
- Precompute enriched search plans.

### Speed Layer

- Consume search events from Kafka.
- Detect emerging query trends.
- Trigger lightweight enrichment.
- Update query caches asynchronously.

## 11. Personalization

Consume user interaction events through Kafka.

Maintain user affinity profiles in PostgreSQL.

Rerank relevant candidates using brand, category,
and price preferences.

Personalization must preserve explicit search constraints.

## 12. Reliability

- Transactional outbox pattern.
- Idempotent event consumers.
- Product version checks.
- Retry policies.
- Dead-letter topics.
- Dependency health checks.
- Search index rebuilding.
- Graceful degradation when LLM inference is unavailable.

## 13. Local Infrastructure Constraints

- Single Kafka broker using KRaft.
- Single OpenSearch node.
- Initial Kafka JVM heap: 512 MB.
- Initial OpenSearch JVM heap: 1 GB.
- Kafka replication factor: 1.
- Initial Kafka event retention: 24 hours.
- Local models loaded as required.

Actual resource consumption must be measured.

Single-node infrastructure does not provide production
high availability.

## 14. Out of Scope

- Payment processing.
- Shopping cart management.
- Order fulfillment.
- Shipping and logistics.
- Production cloud deployment.

## 15. Design Tradeoffs

PostgreSQL alone could support the local catalog scale.

OpenSearch and Kafka are deliberately introduced to
explore specialized retrieval, event-driven architecture,
eventual consistency, and distributed system reliability.

The additional operational complexity is accepted for
educational purposes.
