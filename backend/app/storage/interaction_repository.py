from uuid import UUID

from backend.app.models.interaction import InteractionEvent
from backend.app.storage import database


class InteractionRepository:

    def save(self, event: InteractionEvent) -> bool:

        query = """
            INSERT INTO user_interactions (
                event_id,
                schema_version,
                user_id,
                product_id,
                event_type,
                occurred_at
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (event_id) DO NOTHING
            RETURNING event_id
        """

        # Duplicate events must not increase user affinity
        with database.pool.connection() as conn:
            row = conn.execute(
                query,
                (
                    event.event_id,
                    event.schema_version,
                    event.user_id,
                    event.product_id,
                    event.event_type.value,
                    event.occurred_at,
                ),
            ).fetchone()

        return row is not None

    def exists(self, event_id: UUID) -> bool:
        with database.pool.connection() as conn:
            row = conn.execute(
                """
                SELECT 1
                FROM user_interactions
                WHERE event_id = %s
                """,
                (event_id,),
            ).fetchone()

        return row is not None

    def count(self, user_id: str) -> int:
        with database.pool.connection() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS total
                FROM user_interactions
                WHERE user_id = %s
                """,
                (user_id,),
            ).fetchone()

        return row["total"]