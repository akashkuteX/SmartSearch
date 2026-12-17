CREATE TABLE IF NOT EXISTS search_events (
    event_id UUID PRIMARY KEY,

    schema_version INTEGER NOT NULL,

    occurred_at TIMESTAMPTZ NOT NULL,

    query TEXT NOT NULL,

    normalized_query TEXT NOT NULL,

    query_key TEXT NOT NULL,

    filters JSONB NOT NULL,

    strategy VARCHAR(20) NOT NULL
        CHECK (strategy IN (
            'keyword',
            'semantic',
            'hybrid'
        )),

    enriched BOOLEAN NOT NULL DEFAULT FALSE,

    result_count INTEGER NOT NULL
        CHECK (result_count >= 0),

    cache_tier VARCHAR(20)
        CHECK (cache_tier IN (
            'l1',
            'l2',
            'semantic',
            'miss'
        )),

    latency_ms DOUBLE PRECISION NOT NULL
        CHECK (latency_ms >= 0),

    ingested_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_search_events_occurred_at
    ON search_events (occurred_at);

CREATE INDEX IF NOT EXISTS idx_search_events_query_key
    ON search_events (query_key, occurred_at DESC);