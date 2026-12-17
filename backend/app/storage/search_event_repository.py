from psycopg.types.json import Jsonb

from backend.app.storage import database
from backend.app.models.events import SearchEvent
from backend.app.models.search import SearchRequest
from backend.app.cache.key_builder import CacheKeyBuilder


class SearchEventRepository:

    def __init__(self):
        self.key_builder = CacheKeyBuilder(
            version="analytics-v1"
        )

    def save(self, event: SearchEvent) -> bool:

        normalized_query = self.key_builder.normalize_query(
            event.query
        )

        if not normalized_query:
            raise ValueError("Search query cannot be empty")

        request = SearchRequest(
            query=event.query,
            filters=event.filters,
        )

        query_key = self.key_builder.build(
            request,
            strategy=event.strategy,
        )

        sql = """
            INSERT INTO search_events (
                event_id,
                schema_version,
                occurred_at,
                query,
                normalized_query,
                query_key,
                filters,
                strategy,
                enriched,
                result_count,
                cache_tier,
                latency_ms
            )
            VALUES (
                %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s
            )
            ON CONFLICT (event_id) DO NOTHING
            RETURNING event_id
        """

        params = (
            event.event_id,
            event.schema_version,
            event.occurred_at,
            event.query,
            normalized_query,
            query_key,
            Jsonb(event.filters.model_dump(mode="json")),
            event.strategy,
            event.enriched,
            event.result_count,
            event.cache_tier.value if event.cache_tier else None,
            event.latency_ms,
        )

        # Commit the transaction before returning
        with database.pool.connection() as conn:
            result = conn.execute(sql, params).fetchone()
            inserted = result is not None

        return inserted

    def count(self) -> int:

        with database.pool.connection() as conn:
            result = conn.execute(
                "SELECT COUNT(*) AS total FROM search_events"
            ).fetchone()

        return result["total"]

    def exists(self, event_id) -> bool:

        with database.pool.connection() as conn:
            result = conn.execute(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM search_events
                    WHERE event_id = %s
                ) AS found
                """,
                (event_id,),
            ).fetchone()

        return result["found"]