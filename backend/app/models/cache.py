from datetime import datetime, timezone
from enum import Enum
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.app.models.query_plan import QueryExecutionPlan
from backend.app.models.query_understanding import QueryUnderstanding


class CacheTier(str, Enum):
    L1 = "l1"
    L2 = "l2"
    SEMANTIC = "semantic"
    MISS = "miss"


class CachedEnrichment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    normalized_query: str = Field(min_length=1, max_length=300)
    version: str = Field(min_length=1)
    created_at: datetime
    expires_at: datetime
    understanding: QueryUnderstanding
    execution_plan: QueryExecutionPlan

    @model_validator(mode="after")
    def validate_entry(self) -> Self:
        # Require timezone-aware timestamps
        if (
            self.created_at.utcoffset() is None
            or self.expires_at.utcoffset() is None
        ):
            raise ValueError("Cache timestamps must be timezone-aware")

        # Ensure a valid expiration window
        if self.expires_at <= self.created_at:
            raise ValueError("Expiration must be after creation")

        # Ensure both models belong to the same query
        if (
            self.understanding.original_query
            != self.execution_plan.original_query
        ):
            raise ValueError("Cached query mismatch")

        return self

    def is_expired(self) -> bool:
        return datetime.now(timezone.utc) >= self.expires_at


class CacheLookupResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tier: CacheTier
    entry: CachedEnrichment | None = None
    similarity: float | None = Field(default=None, ge=-1, le=1)

    @model_validator(mode="after")
    def validate_lookup(self) -> Self:
        # A miss cannot contain a cached entry
        if self.tier == CacheTier.MISS:
            if self.entry is not None:
                raise ValueError("Cache miss cannot contain an entry")
        elif self.entry is None:
            raise ValueError("Cache hit must contain an entry")

        # Semantic hits require a similarity score
        if self.tier == CacheTier.SEMANTIC:
            if self.similarity is None:
                raise ValueError("Semantic hit requires similarity")
        elif self.similarity is not None:
            raise ValueError("Only semantic hits have similarity")

        return self

    @property
    def hit(self) -> bool:
        return self.tier != CacheTier.MISS