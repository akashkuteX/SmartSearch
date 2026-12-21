import logging
from time import perf_counter
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from psycopg import OperationalError
from psycopg_pool import PoolTimeout, PoolClosed

from backend.app.api.dependencies import (
    get_popularity_repository,
    get_similarity_service,
    get_personalized_service,
)
from backend.app.models.recommendation import (
    RecommendationResponse,
)
from backend.app.storage.popularity_repository import (
    PopularityRepository,
)
from backend.app.storage.similarity_repository import (
    ProductNotFoundError,
)
from backend.app.recommendations.similarity_service import (
    SimilarityService,
)
from backend.app.recommendations.personalized_service import (
    PersonalizedService,
)

from backend.app.core.service_metrics import (
    observe_recommendation,
)


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/v1/recommendations",
    tags=["Recommendations"],
)

DATABASE_ERRORS = (
    OperationalError,
    PoolTimeout,
    PoolClosed,
)


@router.get(
    "/trending",
    response_model=RecommendationResponse,
)

@observe_recommendation("trending")
def get_trending(
    limit: int = Query(default=20, ge=1, le=100),
    days: int = Query(default=30, ge=1, le=90),
    currency: str = Query(
        default="INR",
        pattern=r"^[A-Za-z]{3}$",
    ),
    repository: PopularityRepository = Depends(
        get_popularity_repository
    ),
) -> RecommendationResponse:

    started_at = perf_counter()
    currency = currency.upper()

    strategy = "trending"
    degraded = False

    try:

        results = repository.get_trending(
            limit=limit,
            days=days,
            currency=currency,
        )

        # Fall back when interaction history is unavailable
        if not results:

            strategy = "popular"
            degraded = True

            results = repository.get_popular(
                limit=limit,
                currency=currency,
            )

    except DATABASE_ERRORS as error:

        logger.exception("Trending recommendations unavailable")

        raise HTTPException(
            status_code=503,
            detail="Recommendation service unavailable",
        ) from error

    return RecommendationResponse(
        strategy=strategy,
        results=results,
        total=len(results),
        took_ms=round(
            (perf_counter() - started_at) * 1000,
            2,
        ),
        degraded=degraded,
    )


@router.get(
    "/similar/{product_id}",
    response_model=RecommendationResponse,
)

@observe_recommendation("similar")
def get_similar(
    product_id: UUID,
    limit: int = Query(default=20, ge=1, le=100),
    currency: str = Query(
        default="INR",
        pattern=r"^[A-Za-z]{3}$",
    ),
    service: SimilarityService = Depends(
        get_similarity_service
    ),
) -> RecommendationResponse:

    try:

        return service.recommend(
            product_id=product_id,
            limit=limit,
            fallback_currency=currency.upper(),
        )

    except ProductNotFoundError as error:

        raise HTTPException(
            status_code=404,
            detail="Product not found",
        ) from error

    except DATABASE_ERRORS as error:

        logger.exception("Similarity recommendations unavailable")

        raise HTTPException(
            status_code=503,
            detail="Recommendation service unavailable",
        ) from error


@router.get(
    "/personalized",
    response_model=RecommendationResponse,
)

@observe_recommendation("personalized")
def get_personalized(
    user_id: str = Query(
        min_length=1,
        max_length=128,
    ),
    limit: int = Query(default=20, ge=1, le=100),
    currency: str = Query(
        default="INR",
        pattern=r"^[A-Za-z]{3}$",
    ),
    service: PersonalizedService = Depends(
        get_personalized_service
    ),
) -> RecommendationResponse:

    user_id = user_id.strip()

    if not user_id:

        raise HTTPException(
            status_code=422,
            detail="User ID cannot be blank",
        )

    try:

        return service.recommend(
            user_id=user_id,
            limit=limit,
            currency=currency.upper(),
        )

    except DATABASE_ERRORS as error:

        logger.exception("Personalized recommendations unavailable")

        raise HTTPException(
            status_code=503,
            detail="Recommendation service unavailable",
        ) from error