from datetime import datetime, timezone
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, AwareDatetime

from backend.app.models.search import SearchFilters
from backend.app.models.cache import CacheTier


class SearchEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: UUID = Field(default_factory=uuid4)
    event_type: Literal["search.completed"] = "search.completed"
    schema_version: Literal[1] = 1

    occurred_at: AwareDatetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    query: str = Field(min_length=1, max_length=300)
    filters: SearchFilters = Field(default_factory=SearchFilters)

    strategy: Literal["keyword", "semantic", "hybrid"]
    enriched: bool = False

    result_count: int = Field(ge=0)
    cache_tier: CacheTier | None = None
    latency_ms: float = Field(ge=0, allow_inf_nan=False)