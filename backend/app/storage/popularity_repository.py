from datetime import datetime, timedelta, timezone
from math import isfinite

from backend.app.storage import database
from backend.app.models.recommendation import RecommendationHit


class PopularityRepository:

    def get_trending(
        self,
        limit: int = 20,
        days: int = 30,
        half_life_days: float = 3.0,
        currency: str = "INR",
    ) -> list[RecommendationHit]:

        if not 1 <= limit <= 100:
            raise ValueError("Limit must be between 1 and 100")

        if days <= 0:
            raise ValueError("Days must be positive")

        if (
            not isfinite(half_life_days)
            or half_life_days <= 0
        ):
            raise ValueError("Half-life must be positive")

        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(days=days)

        # Aggregate recency-weighted interactions
        query = """
            WITH popularity AS (
                SELECT
                    ui.product_id,
                    SUM(
                        CASE ui.event_type
                            WHEN 'impression' THEN 0.1
                            WHEN 'click' THEN 1.0
                            WHEN 'wishlist' THEN 2.0
                            WHEN 'add_to_cart' THEN 3.0
                            WHEN 'purchase' THEN 5.0
                            ELSE 0.0
                        END
                        *
                        POWER(
                            2.0,
                            -EXTRACT(
                                EPOCH FROM (
                                    %s::timestamptz - ui.occurred_at
                                )
                            ) / 86400.0 / %s
                        )
                    ) AS popularity_score
                FROM user_interactions ui
                WHERE ui.occurred_at >= %s
                  AND ui.occurred_at <= %s
                GROUP BY ui.product_id
            )
            SELECT
                p.product_id,
                p.sku,
                p.title,
                p.description,
                p.brand,
                p.price,
                p.currency,
                p.stock,
                p.rating,
                p.image_url,
                pop.popularity_score
                    AS recommendation_score
            FROM popularity pop
            JOIN products p
                ON pop.product_id = p.product_id
            WHERE p.stock > 0
              AND p.currency = %s
            ORDER BY
                pop.popularity_score DESC,
                p.product_id
            LIMIT %s
        """

        with database.pool.connection() as conn:

            rows = conn.execute(
                query,
                (
                    now,
                    half_life_days,
                    cutoff,
                    now,
                    currency,
                    limit,
                ),
            ).fetchall()

        return [
            RecommendationHit(
                **row,
                reason="Trending based on recent interactions",
            )
            for row in rows
        ]

    def get_popular(
        self,
        limit: int = 20,
        currency: str = "INR",
    ) -> list[RecommendationHit]:

        if not 1 <= limit <= 100:
            raise ValueError("Limit must be between 1 and 100")

        # Use catalog quality when interaction data is unavailable
        query = """
            SELECT
                product_id,
                sku,
                title,
                description,
                brand,
                price,
                currency,
                stock,
                rating,
                image_url,
                COALESCE(rating, 0) / 5.0
                    AS recommendation_score
            FROM products
            WHERE stock > 0
              AND currency = %s
            ORDER BY
                rating DESC NULLS LAST,
                review_count DESC,
                product_id
            LIMIT %s
        """

        with database.pool.connection() as conn:

            rows = conn.execute(
                query,
                (currency, limit),
            ).fetchall()

        return [
            RecommendationHit(
                **row,
                reason="Highly rated product",
            )
            for row in rows
        ]