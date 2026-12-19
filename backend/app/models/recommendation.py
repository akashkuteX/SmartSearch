from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend.app.models.search import SearchHit


RecommendationStrategy = Literal[
    "trending",
    "popular",
    "similar",
    "personalized",
]


class RecommendationHit(SearchHit):

    recommendation_score: float = Field(
        ge=0,
        allow_inf_nan=False,
    )

    reason: str


class RecommendationResponse(BaseModel):

    model_config = ConfigDict(extra="forbid")

    strategy: RecommendationStrategy

    user_id: str | None = None
    seed_product_id: UUID | None = None

    results: list[RecommendationHit]

    total: int = Field(ge=0)

    took_ms: float = Field(
        ge=0,
        allow_inf_nan=False,
    )

    degraded: bool = False