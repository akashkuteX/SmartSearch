from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    slug: str = Field(min_length=1, max_length=150)


class ProductCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=100)
    category_id: UUID
    title: str = Field(min_length=1, max_length=500)
    description: str = ""
    brand: str = Field(min_length=1, max_length=150)

    price: Decimal = Field(
        ge=0, max_digits=12, decimal_places=2
    )

    currency: str = Field(
        default="USD", pattern=r"^[A-Z]{3}$"
    )

    stock: int = Field(default=0, ge=0)

    rating: Decimal | None = Field(
        default=None, ge=0, le=5, decimal_places=2
    )

    review_count: int = Field(default=0, ge=0)
    image_url: str | None = None

    attributes: dict[str, Any] = Field(
        default_factory=dict
    )


class Product(ProductCreate):
    product_id: UUID
    version: int
    created_at: datetime
    updated_at: datetime

class ProductDetails(ProductCreate):
    product_id: UUID