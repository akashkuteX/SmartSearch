import hashlib
import re
from decimal import Decimal, InvalidOperation
from uuid import UUID

from backend.app.models.product import ProductCreate


def parse_price(value: str) -> Decimal:
    # Remove currency symbols and separators
    cleaned = value.replace("₹", "").replace(",", "").strip()
    return Decimal(cleaned)


def parse_rating(value: str) -> Decimal | None:
    try:
        rating = Decimal(value.strip())

        if rating.is_finite() and 0 <= rating <= 5:
            return rating

    except InvalidOperation:
        pass

    return None


def parse_count(value: str) -> int | None:
    try:
        count = int(value.replace(",", "").strip())
        return count if count >= 0 else None
    except ValueError:
        return None


def category_slug(category: str) -> str:
    # Generate a stable category identifier
    slug = re.sub(r"[^a-z0-9]+", "-", category.lower())
    digest = hashlib.sha256(category.encode()).hexdigest()[:12]

    return f"{slug.strip('-')[:130]}-{digest}"


def synthetic_stock(sku: str) -> int:
    # Generate repeatable development inventory
    digest = hashlib.sha256(sku.encode()).hexdigest()

    return int(digest[:8], 16) % 101


def transform_product(
    row: dict,
    category_id: UUID,
) -> ProductCreate:

    sku = row["product_id"].strip()

    return ProductCreate(
        sku=sku,
        category_id=category_id,
        title=row["product_name"].strip(),
        description=row["about_product"].strip(),
        brand="Unknown",
        price=parse_price(row["discounted_price"]),
        currency="INR",
        stock=synthetic_stock(sku),
        rating=parse_rating(row["rating"]),
        review_count=0,
        image_url=row["img_link"].strip() or None,
        attributes={
            "category_path": row["category"],
            "product_url": row["product_link"],
            "rating_count": parse_count(row["rating_count"]),
            "stock_is_synthetic": True,
            "source": "amazon_sales_dataset",
        },
    )