import hashlib
import json
from decimal import Decimal
from typing import Literal

from backend.app.models.search import SearchRequest


class CacheKeyBuilder:
    def __init__(self, version: str = "v1"):
        if not version.strip():
            raise ValueError("Cache version cannot be empty")

        self.version = version.strip()

    @staticmethod
    def normalize_query(query: str) -> str:
        # Normalize case and whitespace
        return " ".join(query.casefold().split())

    @staticmethod
    def normalize_decimal(value: Decimal | None) -> str | None:
        # Normalize equivalent numeric values
        if value is None:
            return None

        if value == 0:
            return "0"

        return format(value.normalize(), "f")

    def build(
        self,
        request: SearchRequest,
        strategy: Literal["keyword", "semantic", "hybrid"] = "hybrid",
    ) -> str:
        normalized_query = self.normalize_query(request.query)

        if not normalized_query:
            raise ValueError("Cache query cannot be empty")

        # Serialize explicit filters
        filters = request.filters.model_dump(mode="json")

        # Normalize equivalent price values
        filters["min_price"] = self.normalize_decimal(
            request.filters.min_price
        )
        filters["max_price"] = self.normalize_decimal(
            request.filters.max_price
        )

        # Build deterministic key payload
        payload = {
            "query": normalized_query,
            "filters": filters,
            "strategy": strategy,
            "version": self.version,
        }

        # Generate canonical JSON
        serialized = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )

        # Generate stable SHA-256 digest
        digest = hashlib.sha256(
            serialized.encode("utf-8")
        ).hexdigest()

        return f"smartsearch:enrichment:{self.version}:{digest}"