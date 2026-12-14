from decimal import Decimal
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
)
from backend.app.models.search import (
    SearchFilters,
    SearchRequest,
    SearchResponse,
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

from backend.app.api.dependencies import (
    get_query_understanding_service,
)
from backend.app.search.query_understanding_service import (
    QueryUnderstandingService,
)


router = APIRouter(
    prefix="/v1",
    tags=["Search"],
)


@router.get(
    "/search",
    response_model=SearchResponse,
)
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
):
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
        # Route hybrid search requests
        # Execute requested retrieval strategy
        if mode == "hybrid" and request.query.strip():
            response = hybrid_service.search(request)

        elif mode == "semantic":
            response = semantic_service.search(request)

        else:
            response = service.search(request)

        # Attach optional query interpretation
        if enrich and request.query.strip():
            interpretation = understanding_service.understand(
                request.query
            )

            response = response.model_copy(
                update={"query_understanding": interpretation}
            )

        return response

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