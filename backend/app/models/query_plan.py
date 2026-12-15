from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.app.models.query_understanding import (
    ExtractedFilters,
    QueryAttribute,
    QueryIntent,
)
from backend.app.models.search import SearchFilters


MAX_EXPANSION_CANDIDATES = 10
MAX_SELECTED_ALTERNATIVES = 3


class ExpansionCandidate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    product_id: UUID
    title: str = Field(min_length=1, max_length=500)
    description: str = Field(default="", max_length=500)
    score: float | None = None


class ExpansionSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    selected_product_ids: list[UUID] = Field(
        default_factory=list,
        max_length=MAX_SELECTED_ALTERNATIVES,
    )

    @model_validator(mode="after")
    def validate_unique_ids(self) -> Self:
        # Reject duplicate product selections
        if len(self.selected_product_ids) != len(
            set(self.selected_product_ids)
        ):
            raise ValueError("Duplicate product IDs are not allowed")

        return self


class QueryExecutionPlan(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    original_query: str = Field(min_length=1, max_length=300)
    search_query: str = Field(min_length=1, max_length=300)

    intent: QueryIntent = QueryIntent.UNKNOWN

    strategy: Literal[
        "keyword", "semantic", "hybrid"
    ] = "hybrid"

    alternatives: list[ExpansionCandidate] = Field(
        default_factory=list,
        max_length=MAX_SELECTED_ALTERNATIVES,
    )

    filters: SearchFilters = Field(
        default_factory=SearchFilters
    )

    extracted_filters: ExtractedFilters = Field(
        default_factory=ExtractedFilters
    )

    filter_conflicts: list[
        Literal["price_range", "currency", "brand"]
    ] = Field(default_factory=list, max_length=3)

    hard_attributes: list[QueryAttribute] = Field(
        default_factory=list,
        max_length=20,
    )

    soft_attributes: list[QueryAttribute] = Field(
        default_factory=list,
        max_length=20,
    )

    @model_validator(mode="after")
    def validate_plan(self) -> Self:
        # Reject duplicate alternatives
        product_ids = [
            candidate.product_id
            for candidate in self.alternatives
        ]

        if len(product_ids) != len(set(product_ids)):
            raise ValueError("Duplicate alternatives are not allowed")

        # Preserve attribute constraint types
        if any(
            attribute.constraint != "hard"
            for attribute in self.hard_attributes
        ):
            raise ValueError("Invalid hard attribute")

        if any(
            attribute.constraint != "soft"
            for attribute in self.soft_attributes
        ):
            raise ValueError("Invalid soft attribute")

        return self