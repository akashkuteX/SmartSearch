from math import ceil

from backend.app.models.search import (
    SearchRequest,
    SearchResponse,
    SearchHit,
)
from backend.app.search.query_builder import QueryBuilder
from backend.app.storage.search_repository import (
    SearchRepository,
)
from time import perf_counter

class KeywordSearchService:

    def __init__(self, repository: SearchRepository):
        self.repository = repository

    def search(
        self,
        request: SearchRequest,
    ) -> SearchResponse:
        start = perf_counter()
        # Construct the search query
        query = QueryBuilder.build(request)

        # Execute the query
        response = self.repository.search(query)

        # Transform raw documents into typed results
        results = [
            SearchHit(
                **hit["_source"],
                score=hit["_score"],
            )
            for hit in response["hits"]["hits"]
        ]

        total = response["hits"]["total"]["value"]

        return SearchResponse(
            query=request.query.strip(),
            results=results,
            total=total,
            page=request.page,
            page_size=request.page_size,
            total_pages=ceil(total / request.page_size),
            took_ms=round(
                    (perf_counter() - start) * 1000
                ),
        )