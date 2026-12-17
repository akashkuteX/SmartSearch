from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, AwareDatetime

from backend.app.models.search import SearchFilters


class HotQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query_key: str
    query: str = Field(min_length=1, max_length=300)
    filters: SearchFilters

    strategy: Literal["keyword", "semantic", "hybrid"]

    frequency: int = Field(gt=0)
    enriched_count: int = Field(ge=0)
    average_latency_ms: float = Field(ge=0)
    last_searched_at: AwareDatetime