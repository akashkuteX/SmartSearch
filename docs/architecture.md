# SmartSearch — System Architecture

## 1. Scope and design goals

SmartSearch is a local-first e-commerce retrieval and recommendation platform. It combines lexical and dense retrieval, optional LLM enrichment, layered enrichment caching, behavioral signals, and single-machine deployment.

Design goals:

- Support both literal and natural-language product queries.
- Preserve explicit search constraints and provide useful results without an LLM.
- Reuse validated enrichment across requests.
- Learn from anonymous interaction events without blocking the baseline search path.
- Measure retrieval quality, latency, dependency health, and degradation.
- Reproduce the application in Docker and CI using free local infrastructure.

The evaluated catalog contains 1,351 products across 211 categories. The original 10,000-product local target and larger design exercise (10 million products, roughly 579 average and 2,895 peak search requests per second) are historical planning targets, not validated production capacity.

## 2. Component topology

```mermaid
flowchart TD
    UI[Next.js browser interface] --> API[FastAPI API]
    API --> S[Search services]
    S --> OS[(OpenSearch product index)]
    S --> E[Sentence Transformer]
    E --> OS
    S --> R[Ranking and fusion]
    R --> PG[(PostgreSQL)]
    API --> REC[Recommendation services]
    REC --> PG
    REC --> OS

    API --> CM[Enrichment cache manager]
    CM --> L1[L1 in-memory]
    CM --> L2[(Redis L2)]
    CM --> SC[Semantic enrichment cache]
    SC --> OS
    CM -->|Miss| LLM[Ollama + validation]

    API --> K[Kafka]
    K --> SE[Search event consumer]
    K --> IE[Interaction consumer]
    SE --> PG
    IE --> PG
    PG --> OFF[Offline batch worker]
    OFF --> L2
    OFF --> SC
    OFF --> M[Shared hot-query manifest]
    M --> L1

    API --> P[Prometheus]
    SE --> P
    IE --> P
    P --> G[Grafana]
```

## 3. Catalog and index lifecycle

PostgreSQL is the authoritative store of product identities, category metadata, prices, stock, ratings, and versioned product records. CSV ingestion normalizes and deduplicates source entries by SKU and upserts product records in batches.

OpenSearch contains derived search documents. The initial lexical index is created by the legacy product indexer. The vector indexer adds normalized 384-dimensional embeddings from all-MiniLM-L6-v2 and supports embedding reuse during reindexing.

```mermaid
flowchart LR
    CSV[Compatible CSV] --> ING[Ingestion]
    ING --> PG[(PostgreSQL catalog)]
    PG --> IDX[Lexical indexer]
    PG --> VEC[Vector indexer]
    IDX --> V1[Legacy index]
    VEC --> V2[Vector-enabled index]
    V2 --> C[Validate counts identities versions]
    PG --> C
    V1 --> A[products alias]
    C -->|Atomic switch| A
    A --> Q[Search API]
```

The migration script rejects empty or incompletely embedded catalogs, checks indexed product IDs and versions, and atomically moves the alias from the expected legacy index to the vector-enabled index. The legacy indexer is disabled once that migration has completed.

Catalog synchronization is currently driven by explicit ingestion and indexing commands. A transactional outbox, continuous product-change stream, and automatic product-index consumer are potential extensions; they are not established as deployed features.

## 4. Retrieval and ranking

- Keyword retrieval uses BM25 over indexed product text.
- Semantic retrieval embeds the query and retrieves nearby product vectors using the OpenSearch vector index.
- Hybrid retrieval executes complementary retrieval paths, fuses ranks using reciprocal rank fusion, and applies ranking signals.
- Structured filters and requested ordering constrain or organize relevant products.
- Ranking and recommendation paths can use global and user-specific signals from PostgreSQL.

The measured semantic relevance score exceeded hybrid on the small pooled evaluation. Fusion is a design choice, not a guarantee of superior relevance. See [evaluation results](evaluation-results.md).

## 5. AI enrichment

Baseline search is independent of the LLM. The frontend uses an explicit optional insights request to avoid adding inference latency to ordinary product search.

The enrichment path produces schema-validated query understanding and execution-plan metadata. Guardrails validate interpretations and protect explicit constraints. Query expansion retrieves candidate products for use-case intent and validates selected alternatives. Unknown-intent fallbacks are not stored as successful enrichment.

The current frontend displays insights as informational metadata. Inferred filters and rewrites are not silently applied to the ordinary search results. This separation prevents an uncertain LLM interpretation from replacing user intent.

## 6. Multi-tier enrichment cache

| Tier | Implementation | Purpose |
|---|---|---|
| L1 | cachetools, process-local | Low-overhead exact reuse |
| L2 | Redis | Shared exact-query enrichment |
| Semantic | OpenSearch vector similarity plus constraint compatibility | Conservative reuse of compatible enrichment |

Cache keys include normalized query, explicit filters, retrieval strategy and version. Expiration and compatibility checks prevent incompatible enrichment reuse. Semantic compatibility deliberately trades potential hit rate for constraint preservation; superficially similar shopping queries with different budgets should not be treated as equivalent.

The cache stores enrichment and search-plan metadata rather than final search product lists. L2 hits can be promoted into L1. A manifest provides candidates for background L1 warming.

## 7. Event-driven analytics and personalization

The API publishes search analytics to `search.events` and product interactions to `user.events`. Kafka consumers record events in PostgreSQL using duplicate-safe event IDs and manual offset handling. A successful queue submission is not the same as a completed downstream write.

Interaction signals are used to derive affinity from factors such as product category, brand, price, event type, and recency. Recommendation services provide trending, similar, and personalized results; popularity provides a cold-start fallback. The application supports anonymous identity, not a complete authenticated account or retail checkout system.

The offline worker reads popular historical query configurations, applies a warming policy, enriches eligible queries and writes to distributed caches. It shares the hot-query manifest with the API using a Docker volume. It is a one-off, explicitly invoked batch job; it has no automatic scheduler. The Kafka analytics consumer is not a continuous LLM enrichment engine.

## 8. Reliability and observability

| Mechanism | Purpose |
|---|---|
| API rate limiting and concurrency protection | Bound incoming load |
| LLM concurrency bulkhead | Bound inference concurrency |
| LLM circuit breaker and timeout | Fail fast when inference becomes unavailable |
| Safe cache operations | Prevent optional cache failures from breaking baseline retrieval |
| Readiness and liveness | Surface core and optional dependency failures |
| Event retry and idempotency | Prevent duplicate database effects and manage transient failures |
| Request IDs and structured logging | Correlate request failures |
| Prometheus and Grafana | Monitor API, search, cache, LLM, Kafka and consumer metrics |

Core dependencies can be healthy while an optional dependency is degraded. Readiness reports both status and dependency degradation. The Docker backend health check verifies HTTP readiness success; it does not by itself assert that every optional dependency is healthy.

Slow cold-start inference and some overload responses were observed during local tests. Explicit rejections and degraded responses must be measured separately from successful requests.

## 9. Deployment

| Long-lived service | Role |
|---|---|
| backend | FastAPI application |
| frontend | Next.js standalone server |
| postgres | Authoritative catalog and event persistence |
| opensearch | Retrieval and semantic enrichment index |
| redis | Shared exact-query cache |
| kafka | Single-node KRaft event broker |
| search-consumer | Persist search analytics |
| interaction-consumer | Persist interaction events |
| prometheus | Metrics collection |
| grafana | Monitoring dashboards |

The optional offline-worker service reuses the backend image. The API and offline worker share downloaded embedding files and manifest storage. The CPU-only backend image keeps GPU-based LLM inference on the Windows host, accessed through the Docker host address.

Deployment settings distinguish host-side ports from internal service addresses. The base Compose file provides infrastructure; the deployment override adds application processes and switches monitoring to container-network targets.

Persistent local volumes protect catalog, index, Kafka, dashboard, model and manifest data across container re-creation. Redis is configured as an evictable cache, not durable authoritative storage.

Custom application containers run as non-root with minimal Linux capabilities. Local port binding is not a replacement for authentication, TLS, network segmentation, or production infrastructure hardening.

## 10. Testing and performance boundaries

The CI pipelines validate backend tests against disposable initialized schemas, frontend lint/type/build checks, and Docker image builds. Local smoke tests additionally exercise live Kafka persistence, GPU Ollama connectivity, cache promotion and monitoring. The automated build process does not publish or deploy an external service.

Refer to [evaluation-results.md](evaluation-results.md) for benchmark methodology and figures. The relevance judgment pool is small and AI-assisted; the evaluated inventory is synthetic and brand metadata is incomplete. The measured local workload does not demonstrate service-level availability, replicated data durability, or internet-scale throughput.

## 11. Trade-offs and future work

| Decision | Trade-off |
|---|---|
| PostgreSQL plus OpenSearch | Adds an index lifecycle and consistency boundary in exchange for specialized retrieval |
| Kafka at small catalog scale | Adds operational overhead to demonstrate asynchronous event handling and replay |
| Local LLM | Avoids per-request API charges but introduces hardware limits and cold-start latency |
| CPU embeddings in Docker | Simplifies deployment on modest hardware while potentially increasing retrieval latency |
| Optional AI insights | Protects interactive search latency but limits automatic application of extracted constraints |
| Conservative semantic cache | Reduces unsafe cross-query reuse but limits cache hits |
| Single-machine services | Easy and inexpensive to reproduce; no high availability |

Future work includes continuous catalog change synchronization, stronger evaluation with independently labeled larger query pools, improved relevance and cache policies, authentication and transport security, and replicated deployment. Checkout, payments, fulfillment and production cloud operations remain out of scope.
