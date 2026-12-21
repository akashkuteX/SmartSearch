import asyncio
import logging

from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager, ExitStack

from fastapi import FastAPI, HTTPException
from starlette.concurrency import run_in_threadpool

from backend.app.storage.database import (
    open_pool,
    close_pool,
    check_database,
)
from backend.app.storage.search_client import (
    create_search_client,
)
from backend.app.api.search import router as search_router
from backend.app.embeddings.embedding_service import (
    EmbeddingService,
)
from backend.app.core.config import settings
from backend.app.cache.l1_cache import L1Cache
from backend.app.cache.l2_cache import L2Cache
from backend.app.cache.redis_client import create_redis_client
from backend.app.cache.semantic_cache import SemanticCache
from backend.app.cache.semantic_cache_client import (
    create_semantic_cache_client,
)
from backend.app.cache.cache_manager import CacheManager
from backend.app.storage.semantic_cache_index import (
    create_semantic_cache_index,
)
from backend.app.events.producer import SearchEventProducer
from backend.app.cache.l1_preloader import L1Preloader
from backend.app.cache.refresh_service import CacheRefreshService
from backend.app.api.interactions import (
    router as interactions_router,
)
from backend.app.events.interaction_producer import (
    InteractionEventProducer,
)
from backend.app.api.recommendations import (
    router as recommendations_router,
)
from backend.app.api.products import (
    router as products_router,
)
from backend.app.core.logging import configure_logging
from backend.app.middleware.request_context import (
    RequestContextMiddleware,
    unhandled_error_response,
)
from backend.app.core.metrics import HttpMetrics
from backend.app.middleware.prometheus import (
    PrometheusMiddleware,
)

from backend.app.core.rate_limiter import RateLimiter
from backend.app.core.traffic_middleware import (
    TrafficControlMiddleware,
)


# Configure structured application logging
configure_logging()

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):

    open_pool()

    try:
        with ExitStack() as resources:

            # Initialize OpenSearch
            app.state.search_client = create_search_client()

            resources.callback(
                app.state.search_client.close
            )

            # Initialize embedding model
            app.state.embedder = await run_in_threadpool(
                EmbeddingService
            )

            # Dedicated search executor
            app.state.search_executor = ThreadPoolExecutor(
                max_workers=4,
                thread_name_prefix="search",
            )

            refresh_service = None
            refresh_task = None

            try:

                # Initialize cache manager
                app.state.cache_manager = None

                if settings.cache_enabled:

                    try:

                        redis_client = create_redis_client()

                        resources.callback(
                            redis_client.close
                        )

                        semantic_client = (
                            create_semantic_cache_client()
                        )

                        resources.callback(
                            semantic_client.close
                        )

                        # Initialize semantic cache index
                        try:

                            await run_in_threadpool(
                                create_semantic_cache_index,
                                semantic_client,
                            )

                        except Exception as error:

                            logger.warning(
                                "Cache index initialization failed: %s",
                                type(error).__name__,
                            )

                        l1 = L1Cache(
                            maxsize=settings.cache_l1_maxsize,
                            ttl=settings.cache_l1_ttl,
                            version=settings.cache_version,
                        )

                        l2 = L2Cache(
                            client=redis_client,
                            ttl=settings.cache_l2_ttl,
                            version=settings.cache_version,
                        )

                        semantic = SemanticCache(
                            client=semantic_client,
                            embedder=app.state.embedder,
                            index_name=settings.cache_semantic_index,
                            threshold=settings.cache_similarity_threshold,
                            version=settings.cache_version,
                        )

                        app.state.cache_manager = CacheManager(
                            l1=l1,
                            l2=l2,
                            semantic=semantic,
                            enabled=settings.cache_enabled,
                            version=settings.cache_version,
                            ttl=settings.cache_semantic_ttl,
                        )

                        logger.info(
                            "Cache manager initialized"
                        )

                    except Exception as error:

                        logger.warning(
                            "Cache initialization failed: %s",
                            type(error).__name__,
                        )

                # Initialize L1 preloader
                if app.state.cache_manager is not None:

                    preloader = L1Preloader(
                        app.state.cache_manager
                    )

                    # Warm L1 before accepting requests
                    try:

                        loaded = await run_in_threadpool(
                            preloader.preload
                        )

                        logger.info(
                            "Preloaded %s L1 cache entries",
                            loaded,
                        )

                    except Exception:

                        logger.exception(
                            "L1 preloading failed"
                        )

                    # Start periodic L1 refresh
                    try:

                        refresh_service = CacheRefreshService(
                            preloader=preloader,
                            interval=settings.cache_refresh_interval,
                        )

                        refresh_task = asyncio.create_task(
                            refresh_service.run(),
                            name="cache-refresh",
                        )

                        logger.info(
                            "Cache refresh interval: %s seconds",
                            settings.cache_refresh_interval,
                        )

                    except Exception:

                        logger.exception(
                            "Cache refresh initialization failed"
                        )

                # Initialize Kafka search event producer
                app.state.event_producer = None

                if settings.kafka_enabled:

                    try:

                        producer = SearchEventProducer(
                            bootstrap_servers=settings.kafka_bootstrap_servers,
                            topic=settings.kafka_search_topic,
                            metrics=http_metrics,
                        )

                        resources.callback(
                            producer.close
                        )

                        app.state.event_producer = producer

                        logger.info(
                            "Kafka producer initialized"
                        )

                    except Exception:

                        logger.exception(
                            "Kafka producer initialization failed"
                        )

                # Initialize Kafka interaction producer independently
                app.state.interaction_producer = None

                if settings.kafka_enabled:

                    try:

                        interaction_producer = (
                            InteractionEventProducer(
                                bootstrap_servers=settings.kafka_bootstrap_servers,
                                topic=settings.kafka_interaction_topic,
                                metrics=http_metrics,
                            )
                        )

                        resources.callback(
                            interaction_producer.close
                        )

                        app.state.interaction_producer = (
                            interaction_producer
                        )

                        logger.info(
                            "Interaction producer initialized"
                        )

                    except Exception:

                        logger.exception(
                            "Interaction producer initialization failed"
                        )

                # Application runs until shutdown
                yield

            finally:

                try:

                    # Signal cache refresh to stop
                    if refresh_service is not None:

                        refresh_service.stop()

                    # Wait for refresh operations to finish
                    if refresh_task is not None:

                        try:

                            await refresh_task

                        except Exception:

                            logger.exception(
                                "Cache refresh shutdown failed"
                            )

                finally:

                    # Wait for search tasks to finish
                    await run_in_threadpool(
                        app.state.search_executor.shutdown,
                        wait=True,
                    )

    finally:

        # Close PostgreSQL connection pool
        close_pool()


# --------------------------------------------------
# Application initialization
# --------------------------------------------------

app = FastAPI(
    title="SmartSearch",
    description="AI-powered e-commerce search engine",
    version="0.1.0",
    lifespan=lifespan,
)

rate_limiter = (
    RateLimiter(
        rate=settings.rate_limit_requests_per_second,
        burst=settings.rate_limit_burst,
        max_clients=settings.rate_limit_max_clients,
    )
    if settings.rate_limit_enabled
    else None
)

app.add_middleware(
    TrafficControlMiddleware,
    rate_limiter=rate_limiter,
    max_concurrent_requests=settings.api_max_concurrent_requests,
)

# --------------------------------------------------
# Observability
# --------------------------------------------------

# Initialize Prometheus HTTP metrics
http_metrics = HttpMetrics()

# Register request correlation middleware
app.add_middleware(
    RequestContextMiddleware
)

# Register Prometheus metrics middleware
app.add_middleware(
    PrometheusMiddleware,
    metrics=http_metrics,
)

# Register global exception handler
app.add_exception_handler(
    Exception,
    unhandled_error_response,
)

# Expose Prometheus metrics
app.add_api_route(
    "/metrics",
    http_metrics.response,
    methods=["GET"],
    include_in_schema=False,
)


# --------------------------------------------------
# API routers
# --------------------------------------------------

app.include_router(search_router)
app.include_router(interactions_router)
app.include_router(recommendations_router)
app.include_router(products_router)


# --------------------------------------------------
# Health and readiness endpoints
# --------------------------------------------------

@app.get("/health")
def health():

    # Report application liveness
    return {
        "status": "healthy",
        "service": "smartsearch",
    }


@app.get("/ready")
def readiness():

    # Verify database availability
    try:

        if not check_database():

            raise RuntimeError(
                "Database unavailable"
            )

    except Exception:

        raise HTTPException(
            status_code=503,
            detail="Database unavailable",
        )

    return {
        "status": "ready",
        "database": "healthy",
    }