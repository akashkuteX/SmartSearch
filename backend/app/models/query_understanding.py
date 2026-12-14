
from decimal import Decimal
from enum import Enum
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


# Supported search intents
class QueryIntent(str, Enum):
    PRODUCT_SEARCH = "product_search"
    USE_CASE_SEARCH = "use_case_search"
    UNKNOWN = "unknown"


# Extracted product attribute
class QueryAttribute(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    value: str = Field(min_length=1, max_length=200)
    constraint: Literal["hard", "soft"]


# Supported structured filters
class ExtractedFilters(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    min_price: Decimal | None = Field(default=None, ge=0)
    max_price: Decimal | None = Field(default=None, ge=0)
    brand: str | None = Field(default=None, min_length=1, max_length=150)
    category: str | None = Field(default=None, min_length=1, max_length=150)
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    in_stock: bool | None = None
    min_rating: float | None = Field(default=None, ge=0, le=5)

    # Validate price boundaries
    @model_validator(mode="after")
    def validate_price_range(self) -> Self:
        if (
            self.min_price is not None
            and self.max_price is not None
            and self.min_price > self.max_price
        ):
            raise ValueError("min_price cannot exceed max_price")

        return self


# Complete interpretation of a user query
class QueryUnderstanding(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    original_query: str = Field(min_length=1, max_length=300)
    rewritten_query: str = Field(min_length=1, max_length=300)
    intent: QueryIntent
    product_type: str | None = Field(default=None, max_length=150)

    attributes: list[QueryAttribute] = Field(
        default_factory=list,
        max_length=20,
    )

    filters: ExtractedFilters = Field(
        default_factory=ExtractedFilters,
    )
