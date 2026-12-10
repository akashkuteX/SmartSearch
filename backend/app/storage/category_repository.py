from uuid import UUID

from backend.app.models.product import CategoryCreate
from backend.app.storage import database


class CategoryRepository:

    def upsert_category(
        self, category: CategoryCreate
    ) -> UUID:

        query = """
            INSERT INTO categories (name, slug)
            VALUES (%s, %s)
            ON CONFLICT (slug)
            DO UPDATE SET name = EXCLUDED.name
            RETURNING category_id
        """

        # Insert or update the category
        with database.pool.connection() as conn:
            row = conn.execute(
                query,
                (category.name, category.slug),
            ).fetchone()

            return row["category_id"]