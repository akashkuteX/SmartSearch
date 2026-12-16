from typing import Literal

from backend.app.cache.key_builder import CacheKeyBuilder
from backend.app.models.search import SearchRequest


class ConstraintSignature:

    SAFE_PREFIXES = (
        "please find me ",
        "please show me ",
        "find me ",
        "show me ",
        "search for ",
        "look for ",
    )

    def __init__(self, version: str = "v1"):
        self.key_builder = CacheKeyBuilder(version=version)

    @classmethod
    def canonicalize(cls, query: str) -> str:
        normalized = CacheKeyBuilder.normalize_query(query)

        # Remove only recognized conversational prefixes
        for prefix in cls.SAFE_PREFIXES:
            if normalized.startswith(prefix):
                remaining = normalized[len(prefix):].strip()

                if remaining:
                    return remaining

        return normalized

    def build(
        self,
        request: SearchRequest,
        strategy: Literal[
            "keyword", "semantic", "hybrid"
        ] = "hybrid",
    ) -> str:

        # Preserve explicit request constraints
        canonical_request = request.model_copy(
            deep=True,
            update={
                "query": self.canonicalize(request.query),
            },
        )

        # Reuse deterministic constraint-aware hashing
        return self.key_builder.build(
            canonical_request,
            strategy=strategy,
        )

    def compatible(
        self,
        first: SearchRequest,
        second: SearchRequest,
        strategy: Literal[
            "keyword", "semantic", "hybrid"
        ] = "hybrid",
    ) -> bool:

        return (
            self.build(first, strategy)
            == self.build(second, strategy)
        )