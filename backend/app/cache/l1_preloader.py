import logging

from backend.app.models.search import SearchRequest
from backend.app.offline.hot_query_manifest import (
    HotQueryManifest,
)


logger = logging.getLogger(__name__)


class L1Preloader:

    def __init__(self, cache_manager, manifest=None):
        self.cache_manager = cache_manager
        self.manifest = manifest or HotQueryManifest()

    def preload(self) -> int:

        manager = self.cache_manager

        if (
            manager is None
            or not manager.enabled
            or manager.l1 is None
            or manager.l2 is None
        ):
            logger.warning(
                "L1 preload skipped: cache manager unavailable"
            )
            return 0

        queries = self.manifest.load()
        loaded = 0

        for query in queries:

            try:
                request = SearchRequest(
                    query=query.query,
                    filters=query.filters,
                )

                key = manager.key_builder.build(
                    request,
                    query.strategy,
                )

                # Read only from Redis
                entry = manager.safe_call(
                    manager.l2.get,
                    key,
                )

                if not manager.valid(
                    entry,
                    request,
                    query.strategy,
                ):
                    continue

                # Preserve the original expiration
                entry = manager.rebind(entry, request)

                stored = manager.safe_call(
                    manager.l1.set,
                    key,
                    entry,
                )

                if stored:
                    loaded += 1

            except Exception:
                logger.exception(
                    "L1 preload failed: key=%s",
                    query.query_key,
                )

        logger.info(
            "L1 preload completed: %s/%s",
            loaded,
            len(queries),
        )

        return loaded