from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from time import perf_counter

from backend.app.models.search import (
    SearchRequest,
    SearchResponse,
)
from backend.app.search.keyword_service import (
    KeywordSearchService,
)
from backend.app.search.semantic_service import (
    SemanticSearchService,
)


CANDIDATE_LIMIT = 100


@dataclass
class RetrievalResult:
    keyword: SearchResponse
    semantic: SearchResponse
    took_ms: float


class ParallelRetriever:

    def __init__(
        self,
        keyword_service: KeywordSearchService,
        semantic_service: SemanticSearchService,
        executor: ThreadPoolExecutor,
    ):
        self.keyword_service = keyword_service
        self.semantic_service = semantic_service
        self.executor = executor

    def retrieve(
        self,
        request: SearchRequest,
    ) -> RetrievalResult:

        start = perf_counter()

        # Retrieve candidates independently of pagination
        candidate_request = request.model_copy(
            update={
                "page": 1,
                "page_size": CANDIDATE_LIMIT,
                "sort_by": "relevance",
            },
            deep=True,
        )

        # Submit both retrieval operations
        keyword_future = self.executor.submit(
            self.keyword_service.search,
            candidate_request.model_copy(deep=True),
        )

        semantic_future = self.executor.submit(
            self.semantic_service.search,
            candidate_request.model_copy(deep=True),
        )

        # Collect both results
        keyword_result = keyword_future.result()
        semantic_result = semantic_future.result()

        return RetrievalResult(
            keyword=keyword_result,
            semantic=semantic_result,
            took_ms=round(
                (perf_counter() - start) * 1000,
                2,
            ),
        )