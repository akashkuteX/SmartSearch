# SmartSearch

A local-first, AI-powered e-commerce search platform combining lexical and semantic retrieval, structured query understanding, personalized recommendations, multi-tier caching, and event-driven analytics.

Built to explore practical search and distributed-systems engineering on a single developer machine, without requiring a paid LLM API or cloud infrastructure.

## Highlights

- Keyword, semantic, and hybrid product search with structured filtering and pagination.
- Optional LLM-powered search insights, validated query interpretation, and grounded expansion for use-case queries.
- Reciprocal rank fusion and ranking signals drawn from product and interaction data.
- Trending, similar, and personalized recommendations with cold-start fallback.
- Process-local, Redis, and constraint-aware semantic enrichment caches.
- Kafka-backed search analytics and user interactions, plus an on-demand offline enrichment worker.
- Bounded LLM concurrency, circuit breaking, rate limiting, request protection, and graceful degradation.
- Typed Next.js frontend, FastAPI OpenAPI contract, responsive product discovery, and product details.
- Docker Compose deployment, Prometheus metrics, Grafana dashboards, automated tests, and GitHub Actions CI.

## Architecture

```mermaid
flowchart TD
    U[Browser] --> FE[Next.js frontend]
    FE --> API[FastAPI]
    API --> RET[Keyword / semantic / hybrid retrieval]
    RET --> EMB[Sentence Transformer]
    EMB --> OS[(OpenSearch)]
    RET --> OS
    RET --> RANK[Ranking and result assembly]
    RANK --> PG[(PostgreSQL catalog and signals)]
    RANK --> API

    API -->|Optional enrichment| CM[Enrichment cache manager]
    CM --> L1[Process-local L1]
    CM --> L2[(Redis L2)]
    CM --> SC[Semantic cache]
    SC --> OS
    CM -->|Miss| LLM[Ollama + guardrails]

    API -->|Search and interaction events| K[Kafka]
    K --> W[Independent consumers]
    W --> PG
    PG --> OFF[On-demand enrichment worker]
    OFF --> CM

    API --> P[Prometheus]
    W --> P
    P --> G[Grafana]
```

PostgreSQL is the authoritative catalog. OpenSearch holds a derived product index with lexical and vector fields. An explicit indexing and migration pipeline validates product counts, identities, versions, and embeddings before switching the search alias.

The frontend requests normal product results with enrichment disabled and lets the user opt into AI insights separately. The insights are advisory: inferred filters and alternatives do not automatically change the displayed product list.

See [System Architecture](docs/architecture.md), [Architecture Decisions](docs/architecture-decisions.md), and [Evaluation Results](docs/evaluation-results.md) for details.

## Technology stack

| Area | Technology |
|---|---|
| API | Python 3.12, FastAPI, Pydantic |
| Frontend | Next.js, React, TypeScript, Tailwind CSS, TanStack Query |
| Product catalog | PostgreSQL 16, psycopg |
| Retrieval | OpenSearch 2.19, BM25, HNSW |
| Embeddings | all-MiniLM-L6-v2, 384 dimensions |
| Local inference | Ollama, qwen3:1.7b |
| Caching | cachetools, Redis, OpenSearch semantic cache |
| Events | Apache Kafka, independent consumers |
| Observability | Prometheus, Grafana |
| Deployment | Docker Compose |
| Validation | pytest, Locust, ESLint, TypeScript, GitHub Actions |

## Measured results

Benchmarks were collected on a Windows laptop with 16 GB RAM and an NVIDIA GTX 1650 Ti (4 GB VRAM). The catalog contained **1,351 unique products across 211 categories**. These are local measurements, not production capacity guarantees.

### Search latency

300 measured sequential requests after warm-up; enrichment disabled.

| Mode | P50 | P95 | P99 |
|---|---:|---:|---:|
| Keyword | 23.65 ms | 29.66 ms | 41.17 ms |
| Semantic | 64.31 ms | 88.51 ms | 97.07 ms |
| Hybrid | 121.06 ms | 166.84 ms | 390.20 ms |

### Retrieval quality

Seven queries and 83 pooled, AI-assisted query-product judgments.

| Mode | Precision@5 | Pooled Recall@5 | MRR@5 | NDCG@5 |
|---|---:|---:|---:|---:|
| Keyword | 0.3429 | 0.1718 | 0.4286 | 0.3222 |
| Semantic | 0.6286 | 0.6126 | 0.6429 | 0.6280 |
| Hybrid | 0.5429 | 0.3901 | 0.6190 | 0.5756 |

Semantic retrieval performed best on this limited evaluation. Hybrid retrieval did not outperform semantic retrieval on these queries. The judgment pool is small and AI-assisted, and pooled recall is not recall against the entire catalog.

### Enrichment and caching

| Measurement | Observed latency |
|---|---:|
| Query understanding P50 (12 scenarios) | 1.801 s |
| Query understanding P95 | 3.240 s |
| Uncached enriched API request | 12,293 ms |
| L1-cached enriched API request | 211 ms |
| Direct Redis L2 lookup | 65.205 ms |
| Direct semantic cache lookup | 73.240 ms |

The tested L1 API hit reduced end-to-end latency by 98.28%. Direct cache operations are not comparable to full API requests. Cold inference remains substantially slower than warm inference.

### Recommendations

| Strategy | Average latency |
|---|---:|
| Trending | 10.6 ms |
| Cold-start fallback | 30.4 ms |
| Similar | 144.4 ms |
| Personalized | 241.4 ms |

### Containerized smoke test

The December 23 deployment ran ten long-lived containers. A separate offline enrichment job completed successfully; subsequent enriched API calls returned an L2 hit (1,570 ms) followed by an L1 hit (129 ms). Five warm requests per search mode had medians of 64 ms, 157 ms, and 167 ms for keyword, semantic, and hybrid respectively. These small smoke tests are not a controlled latency comparison with the native benchmark.

## Getting started

### Prerequisites

- Git and Docker Desktop with Docker Compose.
- A running Ollama installation on the host; the Dockerized backend uses CPU embeddings and reaches the host LLM server.
- A compatible Amazon sales catalog CSV. Local datasets and generated model files are intentionally excluded from Git.
- Sufficient disk and RAM for OpenSearch, Kafka, Python dependencies, models, and application images. The tested laptop used 16 GB system RAM.

Clone this repository, open PowerShell in its root directory, and follow the instructions below.

### 1. Configure the environment

For a **new checkout only**, create the local environment file and review its settings:

```powershell
Copy-Item .env.example .env
ollama pull qwen3:1.7b
```

Choose local database credentials before initializing a new PostgreSQL volume. Do not overwrite an existing configuration or commit `.env`.

Define the combined deployment configuration:

```powershell
$composeFiles = @(
    "-f", "docker-compose.yml",
    "-f", "docker-compose.deploy.yml"
)

docker compose @composeFiles --profile offline config --quiet
```

### 2. Start infrastructure and build application images

```powershell
docker compose up -d --wait --wait-timeout 300 postgres opensearch redis kafka

docker compose @composeFiles build backend frontend
```

### 3. Initialize an empty catalog database

Skip this step if the database already contains the initialized schemas.

```powershell
$dbUser = docker compose exec -T postgres printenv POSTGRES_USER
$dbName = docker compose exec -T postgres printenv POSTGRES_DB

Get-Content infrastructure/postgres/migrations/001_create_catalog.sql -Raw |
    docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U $dbUser -d $dbName

Get-Content backend/app/storage/search_events_schema.sql -Raw |
    docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U $dbUser -d $dbName

Get-Content backend/app/storage/user_interactions_schema.sql -Raw |
    docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U $dbUser -d $dbName
```

Create the Kafka topics used by the verified event pipeline. Kafka automatic topic creation is disabled.

```powershell
foreach ($topic in @("search.events", "user.events")) {
    docker compose exec -T kafka /opt/kafka/bin/kafka-topics.sh `
        --bootstrap-server localhost:29092 `
        --create --if-not-exists `
        --topic $topic --partitions 3 --replication-factor 1
}
```

### 4. Import and index a new catalog

Place a compatible CSV at `data/amazon.csv` (or adjust the file name). The source data is not bundled. See the [ingestion transformer](backend/app/ingestion/transformer.py) for the expected column names and normalization rules.

```powershell
$catalogDir = (Resolve-Path .\data).Path

docker compose @composeFiles run --rm --no-deps `
    --volume "${catalogDir}:/input:ro" `
    backend python -m backend.app.ingestion.ingest --file /input/amazon.csv
```

For a **fresh OpenSearch catalog**, run these three commands **in order**:

```powershell
docker compose @composeFiles run --rm --no-deps backend python -m backend.app.indexing.product_indexer
docker compose @composeFiles run --rm --no-deps backend python -m backend.app.indexing.vector_indexer
docker compose @composeFiles run --rm --no-deps backend python -m backend.app.indexing.migrate_vector_index
```

The first command establishes the legacy lexical index and its products alias. The second generates vector-enabled documents. The third validates non-empty and matching catalog counts, identities, and versions before atomically switching the alias.

Do **not** rerun the legacy indexer after migrating an existing catalog to vector search. Use the vector indexer for updates to a compatible, already-migrated catalog. Verify the index migration and alias before starting the backend:

```powershell
curl.exe -fsS "http://127.0.0.1:9201/_cat/aliases/products?v"
```

Model loading and embedding generation can take time on the first run.

### 5. Start the complete application

```powershell
docker compose @composeFiles up -d --wait --wait-timeout 300
docker compose @composeFiles ps
```

| Service | Local URL |
|---|---|
| Frontend | http://localhost:3000 |
| Swagger API | http://127.0.0.1:8001/docs |
| Health | http://127.0.0.1:8001/health |
| Readiness | http://127.0.0.1:8001/ready |
| Prometheus | http://127.0.0.1:9090/targets |
| Grafana | http://127.0.0.1:3001 |

Configure Grafana administrator access for your own local environment.

```powershell
Invoke-RestMethod "http://127.0.0.1:8001/ready" |
    ConvertTo-Json -Depth 10

Invoke-RestMethod "http://127.0.0.1:8001/v1/search?q=headphones&mode=hybrid&enrich=false"
```

If Ollama connectivity fails, verify the host server and its accessibility from Docker before enabling AI enrichment. Do not expose an unauthenticated LLM endpoint to the internet.

### Optional: warm enrichment caches

After accumulating search events:

```powershell
docker compose @composeFiles run --rm offline-worker
```

The batch worker selects hot queries, enriches eligible requests, populates shared caches, and publishes an L1 warming manifest. It is excluded from normal startup via an optional Compose profile. It is not automatically scheduled.

### Stop the application

```powershell
docker compose @composeFiles down
```

Do not add `--volumes` unless you deliberately intend to remove persistent local data.

## API examples

| Endpoint | Purpose |
|---|---|
| `GET /v1/search` | Product search, filtering and optional enrichment |
| `GET /v1/products/{product_id}` | Product details |
| `GET /v1/recommendations/trending` | Trending / popular products |
| `GET /v1/recommendations/personalized` | User recommendations |
| `GET /v1/recommendations/similar/{product_id}` | Similar products |
| `POST /v1/interactions` | Record anonymous product interactions |
| `GET /health` | Liveness |
| `GET /ready` | Dependency readiness and degradation |
| `GET /metrics` | Prometheus metrics |

The live OpenAPI specification and Swagger UI are authoritative for request and response schemas.

## Testing and CI

For local backend testing, initialize the test infrastructure and use a dedicated, disposable database/index environment, not valuable catalog data. Install dependencies in a Python 3.12 virtual environment:

```powershell
python -m pip install -r backend/requirements-dev.txt
python -m pytest backend/tests -q
```

For frontend validation:

```powershell
cd frontend
npm ci
npm run lint
npm run build
npx tsc --noEmit
```

Linux Docker and CI builds use the captured CPU-specific Python constraints file. Native Windows development can retain its compatible GPU runtime.

GitHub Actions runs backend tests with disposable PostgreSQL, OpenSearch, and Redis; frontend lint, build and type validation; and both Docker image builds. All three workflows passed on the December 23, 2026 validation run (commit `c9968c4`). CI does not deploy to an external host; live Kafka and Ollama behavior are additionally covered by local deployment smoke tests.

## Reliability, security, and limitations

- Explicit user filters remain authoritative. LLM-generated interpretations are validated and fallbacks are not treated as successful enrichment.
- LLM bulkheads, circuit breaking, rate limits, and bounded timeouts protect the baseline search path.
- Kafka consumers use manual offset handling and idempotent database writes; Kafka acceptance is not equivalent to completed persistence.
- Application containers run as non-root with dropped Linux capabilities and no-new-privileges. Published ports are restricted to localhost.
- The infrastructure is single-node; OpenSearch security is disabled and Kafka/Redis are not hardened for untrusted networks. This is not a public, authenticated, HTTPS-secured production deployment.
- Inventory values are synthetic; verified brand metadata is not available for the evaluated catalog. Product data and images originate from a third-party dataset and are not redistributed in this repository.
- Continuous transactional-outbox-driven catalog synchronization, multi-node availability, independently labeled relevance evaluation, and external deployment remain future work.

## Design inspiration

Chapter 5 of *System Design for the LLM Era* by Sampriti Mitra. SmartSearch is an independent implementation intended to demonstrate search-system architecture, practical reliability, and measurable engineering trade-offs.
