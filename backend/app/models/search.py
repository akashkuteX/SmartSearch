from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from backend.app.models.query_understanding import (
    QueryUnderstanding,
)


class SearchFilters(BaseModel):
    min_price: Decimal | None = Field(default=None, ge=0)
    max_price: Decimal | None = Field(default=None, ge=0)
    brand: str | None = None
    category_id: UUID | None = None
    currency: str = Field(
        default="INR",
        pattern=r"^[A-Z]{3}$",
    )
    in_stock: bool = False
    min_rating: float | None = Field(
        default=None,
        ge=0,
        le=5,
    )

    @model_validator(mode="after")
    def validate_price_range(self):
        if (
            self.min_price is not None
            and self.max_price is not None
            and self.min_price > self.max_price
        ):
            raise ValueError(
                "min_price cannot exceed max_price"
            )

        return self


class SearchRequest(BaseModel):
    query: str = Field(
        default="",
        max_length=300,
    )

    filters: SearchFilters = Field(
        default_factory=SearchFilters
    )

    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)

    sort_by: Literal[
        "relevance",
        "price_asc",
        "price_desc",
        "rating",
    ] = "relevance"

    @model_validator(mode="after")
    def validate_pagination(self):
        if self.page * self.page_size > 10000:
            raise ValueError(
                "Pagination exceeds the search result window"
            )

        return self


class SearchHit(BaseModel):
    product_id: UUID
    sku: str
    title: str
    description: str
    brand: str
    price: Decimal
    currency: str
    stock: int
    rating: float | None = None
    image_url: str | None = None
    score: float | None = None


class SearchResponse(BaseModel):
    query: str
    results: list[SearchHit]
    total: int
    page: int
    page_size: int
    total_pages: int
    took_ms: float
    mode: Literal["keyword", "semantic", "hybrid"] = "keyword"
    degraded: bool = False
    query_understanding: QueryUnderstanding | None = None