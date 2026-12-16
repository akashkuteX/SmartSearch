import logging
import math

from datetime import datetime, timezone

from opensearchpy import OpenSearch
from opensearchpy.exceptions import TransportError
from pydantic import ValidationError

from backend.app.cache.constraint_signature import ConstraintSignature
from backend.app.cache.key_builder import CacheKeyBuilder
from backend.app.core.config import settings
from backend.app.embeddings.embedding_service import EmbeddingService
from backend.app.models.cache import (
    CachedEnrichment,
    CacheLookupResult,
    CacheTier,
)
from backend.app.models.search import SearchRequest


logger = logging.getLogger(__name__)


class SemanticCache:

    def __init__(
        self,
        client: OpenSearch,
        embedder: EmbeddingService,
        index_name: str = settings.cache_semantic_index,
        threshold: float = settings.cache_similarity_threshold,
        version: str = settings.cache_version,
    ):
        if not 0 <= threshold <= 1:
            raise ValueError("Invalid similarity threshold")

        self.client = client
        self.embedder = embedder
        self.index_name = index_name
        self.threshold = threshold
        self.key_builder = CacheKeyBuilder(version=version)
        self.version = version.strip()
        self.signature = ConstraintSignature(version=self.version)

    @staticmethod
    def miss() -> CacheLookupResult:
        return CacheLookupResult(tier=CacheTier.MISS)

    @staticmethod
    def cosine_similarity(first, second) -> float:
        if not first or len(first) != len(second):
            return -1.0

        dot = sum(a * b for a, b in zip(first, second))
        norm_a = math.sqrt(sum(a * a for a in first))
        norm_b = math.sqrt(sum(b * b for b in second))

        if not norm_a or not norm_b:
            return -1.0

        score = dot / (norm_a * norm_b)

        if not math.isfinite(score):
            return -1.0

        return max(-1.0, min(1.0, score))

    def get(
        self,
        request: SearchRequest,
        strategy="hybrid",
    ) -> CacheLookupResult:

        if not request.query.strip():
            return self.miss()

        try:
            signature = self.signature.build(request, strategy)
            normalized = self.key_builder.normalize_query(request.query)
            vector = self.embedder.embed_query(normalized)

            # Restrict retrieval to compatible active entries
            body = {
                "size": 5,
                "query": {
                    "knn": {
                        "embedding": {
                            "vector": vector,
                            "k": 5,
                            "filter": {
                                "bool": {
                                    "filter": [
                                        {
                                            "term": {
                                                "version": self.version
                                            }
                                        },
                                        {
                                            "term": {
                                                "constraint_signature": signature
                                            }
                                        },
                                        {
                                            "range": {
                                                "expires_at": {
                                                    "gt": "now"
                                                }
                                            }
                                        },
                                    ]
                                }
                            },
                        }
                    }
                },
            }

            response = self.client.search(
                index=self.index_name,
                body=body,
            )

            best = self.miss()

            for hit in response["hits"]["hits"]:
                try:
                    source = hit["_source"]

                    if source["version"] != self.version:
                        continue

                    if source["constraint_signature"] != signature:
                        continue

                    entry = CachedEnrichment.model_validate(
                        source["payload"]
                    )

                    if entry.is_expired():
                        continue

                    if entry.version != self.version:
                        continue

                    # Revalidate compatibility from the payload
                    cached_request = SearchRequest(
                        query=entry.understanding.original_query,
                        filters=entry.execution_plan.filters,
                    )

                    if entry.execution_plan.strategy != strategy:
                        continue

                    if self.signature.build(
                        cached_request, strategy
                    ) != signature:
                        continue

                    # Calculate raw cosine instead of using search score
                    similarity = self.cosine_similarity(
                        vector,
                        source["embedding"],
                    )

                    if similarity < self.threshold:
                        continue

                    if best.similarity is None or similarity > best.similarity:
                        best = CacheLookupResult(
                            tier=CacheTier.SEMANTIC,
                            entry=entry,
                            similarity=similarity,
                        )

                except (ValidationError, KeyError, TypeError, ValueError):
                    continue

            return best

        except (TransportError, ValueError, RuntimeError) as error:
            logger.warning(
                "Semantic cache lookup failed: %s",
                type(error).__name__,
            )
            return self.miss()

    def set(
        self,
        request: SearchRequest,
        entry: CachedEnrichment,
        strategy="hybrid",
    ) -> bool:

        if entry.is_expired() or entry.version != self.version:
            return False

        if entry.execution_plan.strategy != strategy:
            return False

        if entry.execution_plan.filters != request.filters:
            return False

        if entry.understanding.original_query.strip() != request.query.strip():
            return False

        try:
            normalized = self.key_builder.normalize_query(request.query)

            if entry.normalized_query != normalized:
                return False

            key = self.key_builder.build(request, strategy)
            signature = self.signature.build(request, strategy)
            vector = self.embedder.embed_query(normalized)

            document = {
                "cache_key": key,
                "normalized_query": normalized,
                "version": self.version,
                "constraint_signature": signature,
                "created_at": entry.created_at.isoformat(),
                "expires_at": entry.expires_at.isoformat(),
                "embedding": vector,
                "payload": entry.model_dump(mode="json"),
            }

            response = self.client.index(
                index=self.index_name,
                id=key,
                body=document,
                refresh=False,
            )

            return response.get("result") in ("created", "updated")

        except (TransportError, ValueError, RuntimeError) as error:
            logger.warning(
                "Semantic cache write failed: %s",
                type(error).__name__,
            )
            return False