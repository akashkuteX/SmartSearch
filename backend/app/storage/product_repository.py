from uuid import UUID

from psycopg.types.json import Jsonb

from backend.app.models.product import (
    Product,
    ProductCreate,
)
from backend.app.storage import database


PRODUCT_FIELDS = (
    "sku",
    "category_id",
    "title",
    "description",
    "brand",
    "price",
    "currency",
    "stock",
    "rating",
    "review_count",
    "image_url",
    "attributes",
)

UPDATE_FIELDS = PRODUCT_FIELDS[1:]

columns = ", ".join(PRODUCT_FIELDS)

placeholders = ", ".join(
    ["%s"] * len(PRODUCT_FIELDS)
)

assignments = ", ".join(
    f"{field} = EXCLUDED.{field}"
    for field in UPDATE_FIELDS
)

existing_values = ", ".join(
    f"products.{field}"
    for field in UPDATE_FIELDS
)

incoming_values = ", ".join(
    f"EXCLUDED.{field}"
    for field in UPDATE_FIELDS
)


UPSERT_QUERY = f"""
    INSERT INTO products ({columns})
    VALUES ({placeholders})
    ON CONFLICT (sku)
    DO UPDATE SET
        {assignments},
        version = products.version + 1,
        updated_at = NOW()
    WHERE ({existing_values})
        IS DISTINCT FROM ({incoming_values})
    RETURNING *
"""


class ProductRepository:

    @staticmethod
    def _prepare_values(product: ProductCreate):
        # Convert attributes into PostgreSQL JSONB
        data = product.model_dump()
        data["attributes"] = Jsonb(data["attributes"])

        return tuple(
            data[field] for field in PRODUCT_FIELDS
        )

    def upsert_product(
        self, product: ProductCreate
    ) -> Product:

        with database.pool.connection() as conn:
            row = conn.execute(
                UPSERT_QUERY,
                self._prepare_values(product),
            ).fetchone()

            # Retrieve unchanged products
            if row is None:
                row = conn.execute(
                    "SELECT * FROM products WHERE sku = %s",
                    (product.sku,),
                ).fetchone()

            return Product.model_validate(row)

    def upsert_products(
        self, products: list[ProductCreate]
    ) -> int:

        if not products:
            return 0

        values = [
            self._prepare_values(product)
            for product in products
        ]

        # Process the batch in one transaction
        with database.pool.connection() as conn:
            with conn.cursor() as cursor:
                cursor.executemany(
                    UPSERT_QUERY.removesuffix(
                        "RETURNING *\n"
                    ) if False else UPSERT_QUERY.replace(
                        "RETURNING *", ""
                    ),
                    values,
                )

                return cursor.rowcount

    def get_product(
        self, product_id: UUID
    ) -> Product | None:

        with database.pool.connection() as conn:
            row = conn.execute(
                "SELECT * FROM products WHERE product_id = %s",
                (product_id,),
            ).fetchone()

            return Product.model_validate(row) if row else None

    def get_by_sku(self, sku: str) -> Product | None:

        with database.pool.connection() as conn:
            row = conn.execute(
                "SELECT * FROM products WHERE sku = %s",
                (sku,),
            ).fetchone()

            return Product.model_validate(row) if row else None

    def count_products(self) -> int:

        with database.pool.connection() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS total FROM products"
            ).fetchone()

            return row["total"]