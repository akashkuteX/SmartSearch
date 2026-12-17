import logging
from time import perf_counter

from backend.app.models.analytics import HotQuery
from backend.app.models.search import SearchRequest
from backend.app.models.cache import CacheTier
from backend.app.models.query_understanding import QueryIntent
from backend.app.offline.warming_policy import CacheWarmingPolicy


logger = logging.getLogger(__name__)


class BackgroundEnrichmentWorker:

    def __init__(
        self,
        understanding_service,
        planning_service,
        cache_manager,
        warming_policy=None,
    ):
        self.understanding_service = understanding_service
        self.planning_service = planning_service
        self.cache_manager = cache_manager
        self.warming_policy = (
            warming_policy or CacheWarmingPolicy()
        )

    def enrich(
        self,
        hot_query: HotQuery,
        tiers: set[CacheTier] | None = None,
    ) -> str:

        started_at = perf_counter()

        if tiers is None:
            tiers = {
                CacheTier.L2,
                CacheTier.SEMANTIC,
            }

        logger.info(
            "Processing key=%s | frequency=%s | tiers=%s",
            hot_query.query_key,
            hot_query.frequency,
            sorted(tier.value for tier in tiers),
        )

        try:
            request = SearchRequest(
                query=hot_query.query,
                filters=hot_query.filters,
            )

            # Disable automatic cache promotion
            cached = self.cache_manager.get(
                request=request,
                strategy=hot_query.strategy,
                promote=False,
            )

            if cached.hit:

                # Populate missing target tiers
                remaining = tiers - {cached.tier}

                if not remaining:
                    return "cached"

                entry = cached.entry
                key = self.cache_manager.key_builder.build(
                    request,
                    hot_query.strategy,
                )

                # Preserve the original entry expiry
                if CacheTier.L2 in remaining:
                    l2 = self.cache_manager.l2

                    if l2 is None:
                        return "failed"

                    existing = self.cache_manager.safe_call(
                        l2.get,
                        key,
                    )

                    if not self.cache_manager.valid(
                        existing,
                        request,
                        hot_query.strategy,
                    ):
                        stored = self.cache_manager.safe_call(
                            l2.set,
                            key,
                            entry,
                        )

                        if not stored:
                            return "failed"

                if CacheTier.SEMANTIC in remaining:
                    semantic = self.cache_manager.semantic

                    if semantic is None:
                        return "failed"

                    existing = self.cache_manager.safe_call(
                        semantic.get,
                        request,
                        hot_query.strategy,
                    )

                    if (
                        existing is None
                        or not existing.hit
                        or not self.cache_manager.valid(
                            existing.entry,
                            request,
                            hot_query.strategy,
                            semantic=True,
                        )
                    ):
                        stored = self.cache_manager.safe_call(
                            semantic.set,
                            request,
                            entry,
                            hot_query.strategy,
                        )

                        if not stored:
                            return "failed"

                logger.info(
                    "Reused cached enrichment: key=%s",
                    hot_query.query_key,
                )

                return "cached"

            # Generate enrichment on a complete miss
            understanding = self.understanding_service.understand(
                request.query
            )

            if understanding.intent == QueryIntent.UNKNOWN:
                logger.warning(
                    "Unknown intent: key=%s",
                    hot_query.query_key,
                )

                return "skipped"

            plan = self.planning_service.plan(
                request=request,
                understanding=understanding,
                strategy=hot_query.strategy,
            )

            # Populate only selected cache tiers
            stored = self.cache_manager.store(
                request=request,
                understanding=understanding,
                execution_plan=plan,
                strategy=hot_query.strategy,
                tiers=tiers,
            )

            if not stored:
                return "failed"

            logger.info(
                "Background enrichment completed: key=%s",
                hot_query.query_key,
            )

            return "enriched"

        except Exception:
            logger.exception(
                "Background enrichment failed: key=%s",
                hot_query.query_key,
            )

            return "failed"

        finally:
            logger.info(
                "Processing time: key=%s | %.2f ms",
                hot_query.query_key,
                (perf_counter() - started_at) * 1000,
            )

    def run(self, queries: list[HotQuery]) -> dict[str, int]:

        summary = {
            "processed": 0,
            "enriched": 0,
            "cached": 0,
            "skipped": 0,
            "failed": 0,
        }

        # Build popularity-based warming plan
        plan = self.warming_policy.build(queries)

        l2_keys = {
            query.query_key for query in plan.l2
        }

        logger.info(
            "Warming targets: L1=%s | L2=%s | Semantic=%s",
            len(plan.l1),
            len(plan.l2),
            len(plan.semantic),
        )

        for query in plan.semantic:

            tiers = {CacheTier.SEMANTIC}

            if query.query_key in l2_keys:
                tiers.add(CacheTier.L2)

            status = self.enrich(query, tiers)

            summary["processed"] += 1
            summary[status] += 1

        return summary