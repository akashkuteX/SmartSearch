import logging
from decimal import Decimal
from time import perf_counter
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from opensearchpy.exceptions import (
    ConnectionError as SearchConnectionError,
    ConnectionTimeout,
    TransportError,
)
from pydantic import ValidationError

from backend.app.api.dependencies import (
    get_keyword_service,
    get_semantic_service,
    get_hybrid_service,
    get_query_understanding_service,
    get_query_planning_service,
    get_cache_manager,
    get_event_producer,
)
from backend.app.models.enriched_search import (
    EnrichedSearchResponse,
)
from backend.app.models.search import (
    SearchFilters,
    SearchRequest,
)
from backend.app.search.keyword_service import (
    KeywordSearchService,
)
from backend.app.search.semantic_service import (
    SemanticSearchService,
)
from backend.app.search.hybrid_service import (
    HybridSearchService,
)
from backend.app.search.parallel_retriever import (
    RetrievalError,
)
from backend.app.search.query_understanding_service import (
    QueryUnderstandingService,
)
from backend.app.search.query_planning_service import (
    QueryPlanningService,
)
from backend.app.cache.cache_manager import CacheManager
from backend.app.models.cache import CacheTier
from backend.app.events.producer import SearchEventProducer
from backend.app.events.collector import collect_search_event

from backend.app.core.service_metrics import (
    observe_search,
    record_cache_lookup,
)


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/v1",
    tags=["Search"],
)


@router.get(
    "/search",
    response_model=EnrichedSearchResponse,
)

@observe_search
def search_products(
    q: str = Query(default="", max_length=300),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
    brand: str | None = Query(default=None, max_length=150),
    category_id: UUID | None = None,
    currency: str = Query(default="INR", pattern=r"^[A-Z]{3}$"),
    in_stock: bool = False,
    min_rating: float | None = Query(default=None, ge=0, le=5),
    sort_by: Literal[
        "relevance",
        "price_asc",
        "price_desc",
        "rating",
    ] = "relevance",
    mode: Literal[
        "keyword",
        "semantic",
        "hybrid",
    ] = "keyword",
    user_id: str | None = Query(
        default=None,
        min_length=1,
        max_length=128,
    ),
    service: KeywordSearchService = Depends(
        get_keyword_service
    ),
    semantic_service: SemanticSearchService = Depends(
        get_semantic_service
    ),
    hybrid_service: HybridSearchService = Depends(
        get_hybrid_service
    ),
    enrich: bool = False,
    understanding_service: QueryUnderstandingService = Depends(
        get_query_understanding_service
    ),
    planning_service: QueryPlanningService = Depends(
        get_query_planning_service
    ),
    cache_manager: CacheManager | None = Depends(
        get_cache_manager
    ),
    event_producer: SearchEventProducer | None = Depends(
        get_event_producer
    ),
) -> EnrichedSearchResponse:

    # Start request latency measurement
    started_at = perf_counter()

    # Normalize optional user identity
    normalized_user_id = user_id.strip() if user_id else None

    try:
        # Validate cross-field constraints
        request = SearchRequest(
            query=q,
            page=page,
            page_size=page_size,
            sort_by=sort_by,
            filters=SearchFilters(
                min_price=min_price,
                max_price=max_price,
                brand=brand,
                category_id=category_id,
                currency=currency,
                in_stock=in_stock,
                min_rating=min_rating,
            ),
        )

    except ValidationError as error:
        raise HTTPException(
            status_code=422,
            detail=error.errors(
                include_context=False,
                include_input=False,
                include_url=False,
            ),
        ) from error

    try:
        # Execute requested retrieval strategy
        if mode == "hybrid" and request.query.strip():

            # Personalize search for identified users
            if normalized_user_id:
                response = hybrid_service.search(
                    request,
                    user_id=normalized_user_id,
                )
            else:
                response = hybrid_service.search(request)

        elif mode == "semantic":
            response = semantic_service.search(request)

        else:
            response = service.search(request)

        # Convert baseline response to enriched response
        result = EnrichedSearchResponse.model_validate(
            response.model_dump()
        )

        # Run optional query enrichment
        if enrich and request.query.strip():

            cached = None

            # Check cache before invoking the LLM
            if (
                cache_manager is not None
                and cache_manager.enabled
                and not response.degraded
            ):
                result.cache_tier = CacheTier.MISS

                try:
                    cached = cache_manager.get(
                        request,
                        strategy=response.mode,
                    )

                except Exception:
                    record_cache_lookup(failed=True)

                    logger.exception("Cache lookup failed")

                else:
                    if (
                        cached is not None
                        and cached.hit
                        and cached.entry is not None
                    ):
                        record_cache_lookup(cached.tier)

                    else:
                        record_cache_lookup()

            # Reuse cached enrichment
            if (
                cached is not None
                and cached.hit
                and cached.entry is not None
            ):
                result.query_understanding = (
                    cached.entry.understanding
                )

                result.execution_plan = (
                    cached.entry.execution_plan
                )

                result.cache_tier = cached.tier
                result.cache_similarity = cached.similarity

            else:
                try:
                    # Generate enrichment on cache miss
                    interpretation = understanding_service.understand(
                        request.query
                    )

                    result.query_understanding = interpretation

                    result.execution_plan = planning_service.plan(
                        request=request,
                        understanding=interpretation,
                        strategy=response.mode,
                    )

                    # Store successfully generated enrichment
                    if (
                        cache_manager is not None
                        and cache_manager.enabled
                        and result.execution_plan is not None
                        and not response.degraded
                    ):
                        try:
                            cache_manager.store(
                                request=request,
                                understanding=interpretation,
                                execution_plan=result.execution_plan,
                                strategy=response.mode,
                            )

                        except Exception:
                            logger.exception("Cache write failed")

                except Exception as error:
                    logger.warning(
                        "Query enrichment failed: %s",
                        type(error).__name__,
                    )

        # Calculate search processing latency
        latency_ms = (perf_counter() - started_at) * 1000

        # Publish search analytics asynchronously
        collect_search_event(
            producer=event_producer,
            request=request,
            response=result,
            enriched=enrich,
            latency_ms=latency_ms,
        )

        return result

    except RetrievalError as error:
        raise HTTPException(
            status_code=503,
            detail="Search temporarily unavailable",
        ) from error

    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error

    except ConnectionTimeout as error:
        raise HTTPException(
            status_code=504,
            detail="Search service timed out",
        ) from error

    except SearchConnectionError as error:
        raise HTTPException(
            status_code=503,
            detail="Search service unavailable",
        ) from error

    except TransportError as error:
        raise HTTPException(
            status_code=502,
            detail="Search engine request failed",
        ) from error