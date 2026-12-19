from backend.app.models.recommendation import RecommendationHit
from backend.app.storage import database


PRODUCT_COLUMNS = """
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
    COALESCE(p.rating, 0) / 5.0 AS recommendation_score
"""


class RecommendationRepository:

    @staticmethod
    def validate_limit(limit: int):

        if not 1 <= limit <= 100:
            raise ValueError(
                "Limit must be between 1 and 100"
            )

    def get_by_category(
        self,
        category: str,
        limit: int = 20,
        currency: str = "INR",
    ) -> list[RecommendationHit]:

        self.validate_limit(limit)

        category = category.strip().casefold()

        if not category:
            return []

        query = f"""
            SELECT {PRODUCT_COLUMNS}
            FROM products p
            JOIN categories c
                ON p.category_id = c.category_id
            WHERE LOWER(TRIM(c.name)) = %s
                AND p.stock > 0
                AND p.currency = %s
            ORDER BY
                p.rating DESC NULLS LAST,
                p.review_count DESC,
                p.product_id
            LIMIT %s
        """

        with database.pool.connection() as conn:

            rows = conn.execute(
                query,
                (category, currency, limit),
            ).fetchall()

        return [
            RecommendationHit(
                **row,
                reason="Based on your category interests",
            )
            for row in rows
        ]

    def get_discovery(
        self,
        excluded_categories: list[str],
        limit: int = 20,
        currency: str = "INR",
    ) -> list[RecommendationHit]:

        self.validate_limit(limit)

        categories = sorted({
            category.strip().casefold()
            for category in excluded_categories
            if category.strip()
        })

        # Retrieve highly rated products outside known interests
        query = f"""
            SELECT {PRODUCT_COLUMNS}
            FROM products p
            JOIN categories c
                ON p.category_id = c.category_id
            WHERE NOT (
                LOWER(TRIM(c.name)) = ANY(%s::text[])
            )
                AND p.stock > 0
                AND p.currency = %s
            ORDER BY
                p.rating DESC NULLS LAST,
                p.review_count DESC,
                p.product_id
            LIMIT %s
        """

        with database.pool.connection() as conn:

            rows = conn.execute(
                query,
                (categories, currency, limit),
            ).fetchall()

        return [
            RecommendationHit(
                **row,
                reason="Discover something new",
            )
            for row in rows
        ]