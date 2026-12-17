from datetime import datetime, timedelta, timezone

from backend.app.storage import database
from backend.app.models.analytics import HotQuery


class QueryAnalyticsRepository:

    def get_hot_queries(
        self,
        hours: int = 24,
        limit: int = 100,
        min_frequency: int = 2,
    ) -> list[HotQuery]:

        if hours <= 0:
            raise ValueError("Hours must be positive")

        if limit <= 0:
            raise ValueError("Limit must be positive")

        if min_frequency <= 0:
            raise ValueError("Minimum frequency must be positive")

        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(hours=hours)

        sql = """
            SELECT
                query_key,
                MIN(normalized_query) AS query,
                (
                    ARRAY_AGG(
                        filters
                        ORDER BY occurred_at DESC, event_id DESC
                    )
                )[1] AS filters,
                strategy,
                COUNT(*) AS frequency,
                COUNT(*) FILTER (
                    WHERE enriched = TRUE
                ) AS enriched_count,
                AVG(latency_ms) AS average_latency_ms,
                MAX(occurred_at) AS last_searched_at
            FROM search_events
            WHERE occurred_at >= %s
              AND occurred_at < %s
            GROUP BY query_key, strategy
            HAVING COUNT(*) >= %s
            ORDER BY
                frequency DESC,
                last_searched_at DESC,
                query_key ASC
            LIMIT %s
        """

        with database.pool.connection() as conn:
            rows = conn.execute(
                sql,
                (cutoff, now, min_frequency, limit),
            ).fetchall()

        return [
            HotQuery.model_validate(row)
            for row in rows
        ]