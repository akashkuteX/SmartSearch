import argparse
import csv
from decimal import InvalidOperation
from pathlib import Path
from time import perf_counter

from pydantic import ValidationError

from backend.app.models.product import CategoryCreate
from backend.app.storage import database
from backend.app.storage.category_repository import (
    CategoryRepository,
)
from backend.app.storage.product_repository import (
    ProductRepository,
)
from backend.app.ingestion.transformer import (
    category_slug,
    transform_product,
)


def ingest_catalog(
    path: Path,
    batch_size: int = 500,
):
    category_repo = CategoryRepository()
    product_repo = ProductRepository()

    categories = {}
    seen = set()
    batch = []

    processed = 0
    duplicates = 0
    rejected = 0
    changed = 0

    start = perf_counter()

    database.open_pool()

    try:
        with path.open(
            encoding="utf-8-sig",
            newline="",
        ) as file:

            reader = csv.DictReader(file)

            for row in reader:
                processed += 1

                try:
                    sku = row["product_id"].strip()

                    if sku in seen:
                        duplicates += 1
                        continue

                    # Preserve the full category path
                    category = row["category"].strip()

                    if not category:
                        raise ValueError("Missing category")

                    if category not in categories:
                        categories[category] = (
                            category_repo.upsert_category(
                                CategoryCreate(
                                    name=category.split("|")[-1][:150],
                                    slug=category_slug(category),
                                )
                            )
                        )

                    product = transform_product(
                        row,
                        categories[category],
                    )

                except (
                    ValueError,
                    InvalidOperation,
                    ValidationError,
                ) as error:
                    rejected += 1
                    print(f"Rejected row {processed}: {error}")
                    continue

                seen.add(sku)
                batch.append(product)

                # Write complete batches
                if len(batch) >= batch_size:
                    changed += product_repo.upsert_products(batch)
                    batch.clear()

            # Write the remaining products
            if batch:
                changed += product_repo.upsert_products(batch)

        return {
            "processed": processed,
            "duplicates": duplicates,
            "rejected": rejected,
            "valid_products": len(seen),
            "inserted_or_updated": changed,
            "unchanged": len(seen) - changed,
            "database_total": product_repo.count_products(),
            "duration_seconds": round(
                perf_counter() - start, 3
            ),
        }

    finally:
        database.close_pool()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--file",
        type=Path,
        required=True,
    )

    args = parser.parse_args()

    result = ingest_catalog(args.file)

    for key, value in result.items():
        print(f"{key}: {value}")