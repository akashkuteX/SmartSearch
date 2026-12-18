from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from backend.app.models.interaction import InteractionType
from backend.app.storage import database


@dataclass(frozen=True)
class InteractionSignal:
    category: str
    brand: str
    price: float
    event_type: InteractionType
    occurred_at: datetime


class UserProfileRepository:

    def get_interactions(
        self,
        user_id: str,
        days: int = 90,
        limit: int = 1000,
    ) -> list[InteractionSignal]:

        if days <= 0 or limit <= 0:
            raise ValueError("Days and limit must be positive")

        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(days=days)

        query = """
            SELECT
                c.name AS category,
                p.brand,
                p.price,
                ui.event_type,
                ui.occurred_at
            FROM user_interactions ui
            JOIN products p
                ON ui.product_id = p.product_id
            JOIN categories c
                ON p.category_id = c.category_id
            WHERE ui.user_id = %s
                AND ui.occurred_at >= %s
                AND ui.occurred_at <= %s
            ORDER BY ui.occurred_at DESC, ui.event_id
            LIMIT %s
        """

        with database.pool.connection() as conn:
            rows = conn.execute(
                query,
                (user_id, cutoff, now, limit),
            ).fetchall()

        return [
            InteractionSignal(
                category=row["category"],
                brand=row["brand"],
                price=float(row["price"]),
                event_type=InteractionType(row["event_type"]),
                occurred_at=row["occurred_at"],
            )
            for row in rows
        ]