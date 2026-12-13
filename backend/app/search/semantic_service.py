from math import ceil
from time import perf_counter

from backend.app.models.search import (
    SearchRequest,
    SearchResponse,
    SearchHit,
)
from backend.app.search.semantic_query_builder import (
    SemanticQueryBuilder,
    SEMANTIC_CANDIDATE_LIMIT,
)


class SemanticSearchService:

    def __init__(self, repository, embedder):
        self.repository = repository
        self.embedder = embedder

    def search(
        self,
        request: SearchRequest,
    ) -> SearchResponse:

        start = perf_counter()

        query = request.query.strip()

        if not query:
            raise ValueError(
                "Semantic search requires a query"
            )

        # Validate pagination offset
        offset = (request.page - 1) * request.page_size

        if offset >= SEMANTIC_CANDIDATE_LIMIT:
            raise ValueError(
                "Semantic pagination exceeds candidate limit"
            )

        # Generate query embedding
        vector = self.embedder.embed_query(query)

        # Build semantic search query
        body = SemanticQueryBuilder.build(
            request,
            vector,
        )

        # Retrieve semantic candidates
        response = self.repository.search(body)

        # Convert search hits into response models
        results = [
            SearchHit(
                **hit["_source"],
                score=hit["_score"],
            )
            for hit in response["hits"]["hits"]
        ]

        # Sort within retrieved semantic candidates
        if request.sort_by == "price_asc":
            results.sort(
                key=lambda item: (
                    item.price,
                    str(item.product_id),
                )
            )

        elif request.sort_by == "price_desc":
            results.sort(
                key=lambda item: (
                    -item.price,
                    str(item.product_id),
                )
            )

        elif request.sort_by == "rating":
            results.sort(
                key=lambda item: (
                    item.rating is None,
                    -(item.rating or 0),
                    str(item.product_id),
                )
            )

        else:
            results.sort(
                key=lambda item: (
                    -(item.score or 0),
                    str(item.product_id),
                )
            )

        total = len(results)

        # Apply pagination after sorting
        page_results = results[
            offset:offset + request.page_size
        ]

        return SearchResponse(
            query=query,
            results=page_results,
            total=total,
            page=request.page,
            page_size=request.page_size,
            total_pages=ceil(
                total / request.page_size
            ),
            took_ms=round(
                (perf_counter() - start) * 1000,
                2,
            ),
            mode="semantic",
            degraded=False,
        )