import argparse
import logging
from contextlib import ExitStack
from time import perf_counter

from backend.app.core.config import settings
from backend.app.storage.database import open_pool, close_pool
from backend.app.storage.search_client import create_search_client
from backend.app.storage.search_repository import SearchRepository
from backend.app.storage.query_analytics_repository import (
    QueryAnalyticsRepository,
)
from backend.app.storage.semantic_cache_index import (
    create_semantic_cache_index,
)

from backend.app.embeddings.embedding_service import EmbeddingService
from backend.app.search.semantic_service import SemanticSearchService

from backend.app.api.dependencies import (
    get_query_understanding_service,
    get_query_planning_service,
)

from backend.app.cache.redis_client import create_redis_client
from backend.app.cache.semantic_cache_client import (
    create_semantic_cache_client,
)
from backend.app.cache.l2_cache import L2Cache
from backend.app.cache.semantic_cache import SemanticCache
from backend.app.cache.cache_manager import CacheManager

from backend.app.offline.background_enrichment_worker import (
    BackgroundEnrichmentWorker,
)
from backend.app.offline.hot_query_manifest import (
    HotQueryManifest,
)



logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

logger = logging.getLogger(__name__)


def run(hours: int, limit: int, min_frequency: int):

    started_at = perf_counter()

    if not settings.cache_enabled:
        raise RuntimeError("Cache is disabled")

    open_pool()

    try:
        with ExitStack() as resources:

            # Retrieve popular search configurations
            analytics = QueryAnalyticsRepository()

            queries = analytics.get_hot_queries(
                hours=hours,
                limit=limit,
                min_frequency=min_frequency,
            )

            logger.info("Selected %s hot queries", len(queries))

            if not queries:
                return

            # Initialize search infrastructure
            search_client = create_search_client()
            resources.callback(search_client.close)

            embedder = EmbeddingService()

            repository = SearchRepository(search_client)

            semantic_service = SemanticSearchService(
                repository,
                embedder,
            )

            # Reuse online enrichment services
            understanding_service = (
                get_query_understanding_service()
            )

            planning_service = get_query_planning_service(
                semantic_service=semantic_service,
            )

            # Initialize shared caches
            redis_client = create_redis_client()
            resources.callback(redis_client.close)

            semantic_client = create_semantic_cache_client()
            resources.callback(semantic_client.close)

            create_semantic_cache_index(semantic_client)

            l2 = L2Cache(
                client=redis_client,
                ttl=settings.cache_l2_ttl,
                version=settings.cache_version,
            )

            semantic = SemanticCache(
                client=semantic_client,
                embedder=embedder,
                index_name=settings.cache_semantic_index,
                threshold=settings.cache_similarity_threshold,
                version=settings.cache_version,
            )

            # Do not create a process-local L1 cache
            cache_manager = CacheManager(
                l1=None,
                l2=l2,
                semantic=semantic,
                enabled=settings.cache_enabled,
                version=settings.cache_version,
                ttl=settings.cache_semantic_ttl,
            )

            worker = BackgroundEnrichmentWorker(
                understanding_service=understanding_service,
                planning_service=planning_service,
                cache_manager=cache_manager,
            )

            summary = worker.run(queries)
            # Publish the latest L1 warming candidates
            warming_plan = worker.warming_policy.build(queries)

            manifest = HotQueryManifest()
            manifest.save(warming_plan.l1)

            logger.info(
                "Published %s L1 warming candidates",
                len(warming_plan.l1),
            )

            elapsed = perf_counter() - started_at

            print("\nBACKGROUND ENRICHMENT SUMMARY")
            print("-" * 40)

            for key, value in summary.items():
                print(f"{key.capitalize()}: {value}")

            print(f"Total time: {elapsed:.2f} seconds")

    finally:
        close_pool()


def main():

    parser = argparse.ArgumentParser(
        description="SmartSearch offline enrichment worker"
    )

    parser.add_argument("--hours", type=int, default=24)
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--min-frequency", type=int, default=2)

    args = parser.parse_args()

    run(
        hours=args.hours,
        limit=args.limit,
        min_frequency=args.min_frequency,
    )


if __name__ == "__main__":
    main()