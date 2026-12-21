import asyncio
import logging

from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager, ExitStack

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from backend.app.storage.database import (
    open_pool,
    close_pool,
    check_database,
)

from backend.app.storage.search_client import (
    create_search_client,
    create_readiness_search_client,
)

from backend.app.core.readiness import (
    check_opensearch,
    check_redis,
    check_kafka,
    check_ollama,
    evaluate_readiness,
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


# --------------------------------------------------
# Logging configuration
# --------------------------------------------------

configure_logging()

logger = logging.getLogger(__name__)


# --------------------------------------------------
# Application lifecycle
# --------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):

    open_pool()

    try:

        with ExitStack() as resources:

            # Initialize the primary OpenSearch client.
            app.state.search_client = create_search_client()

            resources.callback(
                app.state.search_client.close
            )

            # Dedicated fast-failing readiness client.
            app.state.readiness_search_client = (
                create_readiness_search_client()
            )

            resources.callback(
                app.state.readiness_search_client.close
            )

            # Initialize embedding model.
            app.state.embedder = await run_in_threadpool(
                EmbeddingService
            )

            # Dedicated executor for search operations.
            app.state.search_executor = ThreadPoolExecutor(
                max_workers=4,
                thread_name_prefix="search",
            )

            refresh_service = None
            refresh_task = None

            try:

                # ------------------------------------------
                # Cache initialization
                # ------------------------------------------

                app.state.cache_manager = None
                app.state.redis_client = None

                if settings.cache_enabled:

                    try:

                        redis_client = create_redis_client()

                        app.state.redis_client = redis_client

                        resources.callback(
                            redis_client.close
                        )

                        semantic_client = (
                            create_semantic_cache_client()
                        )

                        resources.callback(
                            semantic_client.close
                        )

                        # Initialize semantic cache index.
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

                        # L1 in-memory cache.
                        l1 = L1Cache(
                            maxsize=settings.cache_l1_maxsize,
                            ttl=settings.cache_l1_ttl,
                            version=settings.cache_version,
                        )

                        # L2 distributed Redis cache.
                        l2 = L2Cache(
                            client=redis_client,
                            ttl=settings.cache_l2_ttl,
                            version=settings.cache_version,
                        )

                        # Semantic query cache.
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

                # ------------------------------------------
                # Cache preloading and background refresh
                # ------------------------------------------

                if app.state.cache_manager is not None:

                    preloader = L1Preloader(
                        app.state.cache_manager
                    )

                    # Warm L1 before accepting requests.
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

                    # Start periodic cache refresh.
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

                # ------------------------------------------
                # Kafka search event producer
                # ------------------------------------------

                app.state.event_producer = None

                if settings.kafka_enabled:

                    try:

                        producer = SearchEventProducer(
                            bootstrap_servers=(
                                settings.kafka_bootstrap_servers
                            ),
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

                # ------------------------------------------
                # Kafka interaction event producer
                # ------------------------------------------

                app.state.interaction_producer = None

                if settings.kafka_enabled:

                    try:

                        interaction_producer = (
                            InteractionEventProducer(
                                bootstrap_servers=(
                                    settings.kafka_bootstrap_servers
                                ),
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

                # Application runs until shutdown.
                yield

            finally:

                try:

                    # Signal cache refresh to stop.
                    if refresh_service is not None:

                        refresh_service.stop()

                    # Wait for refresh operations to finish.
                    if refresh_task is not None:

                        try:

                            await refresh_task

                        except Exception:

                            logger.exception(
                                "Cache refresh shutdown failed"
                            )

                finally:

                    # Wait for active search operations.
                    await run_in_threadpool(
                        app.state.search_executor.shutdown,
                        wait=True,
                    )

    finally:

        # Release PostgreSQL connections.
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


# --------------------------------------------------
# Traffic control
# --------------------------------------------------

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
    max_concurrent_requests=(
        settings.api_max_concurrent_requests
    ),
)


# --------------------------------------------------
# Observability
# --------------------------------------------------

# Initialize Prometheus metrics.
http_metrics = HttpMetrics()

# Register request correlation middleware.
app.add_middleware(
    RequestContextMiddleware
)

# Register Prometheus middleware outside traffic control
# so rejected requests are also recorded.
app.add_middleware(
    PrometheusMiddleware,
    metrics=http_metrics,
)

# Register global exception handler.
app.add_exception_handler(
    Exception,
    unhandled_error_response,
)

# Expose Prometheus metrics.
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

    # Liveness is independent of downstream dependencies.
    return {
        "status": "healthy",
        "service": "smartsearch",
    }


@app.get("/ready")
def readiness(request: Request):

    state = request.app.state

    timeout = settings.readiness_timeout

    # Core dependencies required for search availability.
    critical = {
        "database": lambda: check_database(
            timeout=timeout
        ),

        "opensearch": lambda: check_opensearch(
            getattr(
                state,
                "readiness_search_client",
                None,
            )
        ),
    }

    # Optional dependencies can degrade functionality
    # without making the entire API unavailable.
    optional = {

        "redis": (
            lambda: check_redis(
                getattr(state, "redis_client", None)
            )
        ) if settings.cache_enabled else None,

        "cache_manager": (
            lambda: getattr(
                state,
                "cache_manager",
                None,
            ) is not None
        ) if settings.cache_enabled else None,

        "kafka_search": (
            lambda: check_kafka(
                getattr(state, "event_producer", None),
                timeout,
            )
        ) if settings.kafka_enabled else None,

        "kafka_interaction": (
            lambda: check_kafka(
                getattr(
                    state,
                    "interaction_producer",
                    None,
                ),
                timeout,
            )
        ) if settings.kafka_enabled else None,

        "ollama": lambda: check_ollama(
            host=settings.ollama_host,
            model=settings.ollama_model,
            timeout=timeout,
        ),
    }

    status_code, response = evaluate_readiness(
        critical=critical,
        optional=optional,
    )

    # Preserve backward compatibility with the existing
    # database readiness response field.
    response["database"] = (
        response["dependencies"]["database"]
    )

    return JSONResponse(
        status_code=status_code,
        content=response,
    )