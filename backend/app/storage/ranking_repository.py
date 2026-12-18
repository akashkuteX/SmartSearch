from dataclasses import dataclass
from uuid import UUID

from backend.app.storage import database


@dataclass(frozen=True)
class RankingMetadata:
    product_id: UUID
    category: str
    brand: str
    rating: float | None
    review_count: int


class RankingRepository:

    def get_metadata(
        self,
        product_ids: list[UUID],
    ) -> dict[UUID, RankingMetadata]:

        if not product_ids:
            return {}

        query = """
            SELECT
                p.product_id,
                c.name AS category,
                p.brand,
                p.rating,
                p.review_count
            FROM products p
            JOIN categories c
                ON p.category_id = c.category_id
            WHERE p.product_id = ANY(%s::uuid[])
        """

        # Fetch metadata for all candidates in one query
        with database.pool.connection() as conn:
            rows = conn.execute(
                query,
                (product_ids,),
            ).fetchall()

        return {
            row["product_id"]: RankingMetadata(
                product_id=row["product_id"],
                category=row["category"],
                brand=row["brand"],
                rating=(
                    float(row["rating"])
                    if row["rating"] is not None
                    else None
                ),
                review_count=row["review_count"],
            )
            for row in rows
        }