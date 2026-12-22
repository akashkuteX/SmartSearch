# SmartSearch — Evaluation Results

Evaluation date: December 22, 2026

## Environment

- Local Windows development environment
- NVIDIA GTX 1650 Ti, 4 GB VRAM
- 16 GB system RAM
- Ollama qwen3:1.7b
- PostgreSQL, OpenSearch, Redis and Kafka

## Catalog

| Metric | Result |
|---|---:|
| Products | 1,351 |
| Unique SKUs | 1,351 |
| Categories | 211 |
| Missing images | 0 |
| Invalid prices | 0 |

## Search Performance

300 measured sequential requests after warm-up.
LLM enrichment disabled.

| Mode | P50 | P95 | P99 |
|---|---:|---:|---:|
| Keyword | 23.65 ms | 29.66 ms | 41.17 ms |
| Semantic | 64.31 ms | 88.51 ms | 97.07 ms |
| Hybrid | 121.06 ms | 166.84 ms | 390.20 ms |

## Search Relevance

Seven queries evaluated using 83 pooled, AI-assisted
query-product judgments.

| Mode | Precision@5 | Pooled Recall@5 | MRR@5 | NDCG@5 |
|---|---:|---:|---:|---:|
| Keyword | 0.3429 | 0.1718 | 0.4286 | 0.3222 |
| Semantic | 0.6286 | 0.6126 | 0.6429 | 0.6280 |
| Hybrid | 0.5429 | 0.3901 | 0.6190 | 0.5756 |

## Query Understanding

- Evaluated scenarios: 12
- Scenario pass rate: 100%
- Schema validity: 100%
- P50 latency: 1.801 seconds
- P95 latency: 3.240 seconds

## Cache Performance

| Measurement | Latency |
|---|---:|
| Uncached enriched API request | 12,293 ms |
| L1 cached API request | 211 ms |
| Direct L2 lookup | 65.205 ms |
| Direct semantic lookup | 73.240 ms |

Observed end-to-end improvement for the tested L1 hit:
98.28%.

Direct cache lookup measurements are not full API latencies.

## Recommendations

| Strategy | Average latency |
|---|---:|
| Trending | 10.6 ms |
| Cold start | 30.4 ms |
| Similar | 144.4 ms |
| Personalized | 241.4 ms |

Personalized recommendations covered six categories,
with maximum category concentration of 40%.

## Known Limitations

- Inventory is synthetic demonstration data.
- Verified brand metadata is unavailable.
- The relevance evaluation uses a small AI-assisted
  judgment pool rather than independent human ground truth.
- Semantic cache reuse is intentionally conservative.
- AI insights are informational and do not automatically
  modify product retrieval or apply extracted filters.
- Cold LLM inference remains slower than warm inference.
- Results represent local benchmarks, not production
  concurrency or scalability guarantees.