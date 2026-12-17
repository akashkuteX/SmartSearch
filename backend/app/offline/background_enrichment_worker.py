import logging
from time import perf_counter

from backend.app.models.analytics import HotQuery
from backend.app.models.search import SearchRequest
from backend.app.models.query_understanding import QueryIntent


logger = logging.getLogger(__name__)


class BackgroundEnrichmentWorker:

    def __init__(
        self,
        understanding_service,
        planning_service,
        cache_manager,
    ):
        self.understanding_service = understanding_service
        self.planning_service = planning_service
        self.cache_manager = cache_manager

    def enrich(self, hot_query: HotQuery) -> str:

        started_at = perf_counter()

        logger.info(
            "Processing query: %s | frequency=%s | strategy=%s",
            hot_query.query,
            hot_query.frequency,
            hot_query.strategy,
        )

        try:
            request = SearchRequest(
                query=hot_query.query,
                filters=hot_query.filters,
            )

            # Avoid unnecessary LLM calls
            cached = self.cache_manager.get(
                request=request,
                strategy=hot_query.strategy,
            )

            if cached.hit:
                logger.info(
                    "Cache hit: %s | tier=%s",
                    hot_query.query,
                    cached.tier,
                )

                return "cached"

            logger.info(
                "Cache miss: %s",
                hot_query.query,
            )

            # Understand the search intent
            understanding = self.understanding_service.understand(
                request.query
            )

            logger.info(
                "Detected intent: %s | query=%s",
                understanding.intent,
                hot_query.query,
            )

            if understanding.intent == QueryIntent.UNKNOWN:
                logger.warning(
                    "Skipped query due to unknown intent: %s",
                    hot_query.query,
                )

                return "skipped"

            # Generate a validated execution plan
            plan = self.planning_service.plan(
                request=request,
                understanding=understanding,
                strategy=hot_query.strategy,
            )

            # Store the enriched execution plan
            stored = self.cache_manager.store(
                request=request,
                understanding=understanding,
                execution_plan=plan,
                strategy=hot_query.strategy,
            )

            if not stored:
                logger.warning(
                    "Cache write failed: %s",
                    hot_query.query,
                )

                return "failed"

            logger.info(
                "Background enrichment completed: %s",
                hot_query.query,
            )

            return "enriched"

        except Exception:
            logger.exception(
                "Background enrichment failed: key=%s",
                hot_query.query_key,
            )

            return "failed"

        finally:
            latency_ms = (
                perf_counter() - started_at
            ) * 1000

            logger.info(
                "Query processing time: %s | %.2f ms",
                hot_query.query,
                latency_ms,
            )

    def run(self, queries: list[HotQuery]) -> dict[str, int]:

        summary = {
            "processed": 0,
            "enriched": 0,
            "cached": 0,
            "skipped": 0,
            "failed": 0,
        }

        for query in queries:
            status = self.enrich(query)

            summary["processed"] += 1
            summary[status] += 1

        return summary