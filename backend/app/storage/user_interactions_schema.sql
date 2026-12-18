CREATE TABLE IF NOT EXISTS user_interactions (
    event_id UUID PRIMARY KEY,

    schema_version INTEGER NOT NULL
        CHECK (schema_version = 1),

    user_id VARCHAR(128) NOT NULL
        CHECK (LENGTH(TRIM(user_id)) > 0),

    product_id UUID NOT NULL
        REFERENCES products(product_id),

    event_type VARCHAR(20) NOT NULL
        CHECK (
            event_type IN (
                'impression',
                'click',
                'wishlist',
                'add_to_cart',
                'purchase'
            )
        ),

    occurred_at TIMESTAMPTZ NOT NULL,

    ingested_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_interactions_user_time
ON user_interactions (user_id, occurred_at DESC);

CREATE INDEX IF NOT EXISTS idx_interactions_product
ON user_interactions (product_id);

CREATE INDEX IF NOT EXISTS idx_interactions_occurred_at
ON user_interactions (occurred_at);