import logging

from datetime import datetime, timedelta, timezone

from backend.app.cache.key_builder import CacheKeyBuilder
from backend.app.cache.constraint_signature import ConstraintSignature
from backend.app.models.cache import (
    CachedEnrichment,
    CacheLookupResult,
    CacheTier,
)
from backend.app.models.query_understanding import QueryIntent


logger = logging.getLogger(__name__)


class CacheManager:

    def __init__(
        self,
        l1,
        l2,
        semantic,
        enabled=True,
        version="v1",
        ttl=86400,
    ):
        self.l1 = l1
        self.l2 = l2
        self.semantic = semantic
        self.enabled = enabled
        self.key_builder = CacheKeyBuilder(version)
        self.signature = ConstraintSignature(version)
        self.version = version.strip()
        self.ttl = ttl

    @staticmethod
    def miss():
        return CacheLookupResult(tier=CacheTier.MISS)

    @staticmethod
    def safe_call(operation, *args):
        # Isolate cache failures.
        try:
            return operation(*args)

        except Exception as error:
            logger.warning(
                "Cache operation failed: %s",
                type(error).__name__,
            )
            return None

    def rebind(
        self,
        entry,
        request,
        semantic: bool = False,
    ):
        # Isolate cached objects and preserve expiration.
        result = entry.model_copy(deep=True)

        query = request.query.strip()

        result.normalized_query = (
            self.key_builder.normalize_query(query)
        )

        result.understanding.original_query = query

        # Preserve the AI-generated rewrite on exact cache hits.
        # Reset it only when reusing enrichment across queries.
        if semantic:
            result.understanding.rewritten_query = query

        result.execution_plan.original_query = query
        result.execution_plan.search_query = query

        result.execution_plan.filters = (
            request.filters.model_copy(deep=True)
        )

        return result

    def valid(
        self,
        entry,
        request,
        strategy,
        semantic=False,
    ):
        if entry is None:
            return False

        # Reject expired or incompatible cache versions.
        if entry.is_expired() or entry.version != self.version:
            return False

        # Preserve the requested retrieval strategy.
        if entry.execution_plan.strategy != strategy:
            return False

        # Prevent reuse across incompatible explicit filters.
        if entry.execution_plan.filters != request.filters:
            return False

        cached_query = entry.understanding.original_query

        if semantic:
            return (
                self.signature.canonicalize(cached_query)
                == self.signature.canonicalize(request.query)
            )

        return (
            self.key_builder.normalize_query(cached_query)
            == self.key_builder.normalize_query(request.query)
        )

    def get(
        self,
        request,
        strategy="hybrid",
        promote: bool = True,
    ):
        if not self.enabled or not request.query.strip():
            return self.miss()

        key = self.key_builder.build(request, strategy)

        # L1: Process-local exact cache.
        if self.l1 is not None:
            entry = self.safe_call(self.l1.get, key)

            if self.valid(entry, request, strategy):
                return CacheLookupResult(
                    tier=CacheTier.L1,
                    entry=self.rebind(entry, request),
                )

        # L2: Distributed exact cache.
        if self.l2 is not None:
            entry = self.safe_call(self.l2.get, key)

            if self.valid(entry, request, strategy):
                entry = self.rebind(entry, request)

                # Promote distributed entries into L1.
                if promote and self.l1 is not None:
                    self.safe_call(
                        self.l1.set,
                        key,
                        entry,
                    )

                return CacheLookupResult(
                    tier=CacheTier.L2,
                    entry=entry,
                )

        # L3: Compatible semantic cache.
        if self.semantic is not None:
            result = self.safe_call(
                self.semantic.get,
                request,
                strategy,
            )

            if result is not None and result.hit:
                if self.valid(
                    result.entry,
                    request,
                    strategy,
                    semantic=True,
                ):
                    # Rebind semantic entries to the new query.
                    entry = self.rebind(
                        result.entry,
                        request,
                        semantic=True,
                    )

                    # Promote semantic hits into exact caches.
                    if promote and self.l1 is not None:
                        self.safe_call(
                            self.l1.set,
                            key,
                            entry,
                        )

                    if promote and self.l2 is not None:
                        self.safe_call(
                            self.l2.set,
                            key,
                            entry,
                        )

                    return CacheLookupResult(
                        tier=CacheTier.SEMANTIC,
                        entry=entry,
                        similarity=result.similarity,
                    )

        return self.miss()

    def store(
        self,
        request,
        understanding,
        execution_plan,
        strategy="hybrid",
        tiers: set[CacheTier] | None = None,
    ):
        if not self.enabled or not request.query.strip():
            return False

        if understanding is None or execution_plan is None:
            return False

        # Populate all cache tiers by default.
        if tiers is None:
            tiers = {
                CacheTier.L1,
                CacheTier.L2,
                CacheTier.SEMANTIC,
            }

        # Skip writes when no tiers are selected.
        if not tiers:
            return False

        # Never cache unknown-intent fallbacks.
        if understanding.intent == QueryIntent.UNKNOWN:
            return False

        now = datetime.now(timezone.utc)

        entry = CachedEnrichment(
            normalized_query=self.key_builder.normalize_query(
                request.query
            ),
            version=self.version,
            created_at=now,
            expires_at=now + timedelta(seconds=self.ttl),
            understanding=understanding.model_copy(
                deep=True
            ),
            execution_plan=execution_plan.model_copy(
                deep=True
            ),
        )

        # Validate compatibility before persisting.
        if not self.valid(entry, request, strategy):
            return False

        key = self.key_builder.build(request, strategy)

        stored = False

        # Populate selected L1 cache.
        if self.l1 is not None and CacheTier.L1 in tiers:
            result = self.safe_call(
                self.l1.set,
                key,
                entry,
            )

            stored = bool(result) or stored

        # Populate selected L2 cache.
        if self.l2 is not None and CacheTier.L2 in tiers:
            result = self.safe_call(
                self.l2.set,
                key,
                entry,
            )

            stored = bool(result) or stored

        # Populate selected semantic cache.
        if (
            self.semantic is not None
            and CacheTier.SEMANTIC in tiers
        ):
            result = self.safe_call(
                self.semantic.set,
                request,
                entry,
                strategy,
            )

            stored = bool(result) or stored

        return stored