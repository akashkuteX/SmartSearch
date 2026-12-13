import logging
from concurrent.futures import Future, ThreadPoolExecutor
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


logger = logging.getLogger(__name__)

CANDIDATE_LIMIT = 100


class RetrievalError(RuntimeError):
    pass


@dataclass
class RetrievalResult:
    keyword: SearchResponse | None
    semantic: SearchResponse | None
    took_ms: float

    @property
    def degraded(self) -> bool:
        return self.keyword is None or self.semantic is None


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

    @staticmethod
    def collect(
        future: Future,
        branch: str,
    ) -> SearchResponse | None:

        try:
            return future.result()

        except Exception:
            logger.exception(
                "%s retrieval failed", branch
            )
            return None

    def retrieve(
        self,
        request: SearchRequest,
    ) -> RetrievalResult:

        start = perf_counter()

        # Retrieve relevance-ranked candidates
        candidate_request = request.model_copy(
            update={
                "page": 1,
                "page_size": CANDIDATE_LIMIT,
                "sort_by": "relevance",
            },
            deep=True,
        )

        keyword_future = self.executor.submit(
            self.keyword_service.search,
            candidate_request.model_copy(deep=True),
        )

        semantic_future = self.executor.submit(
            self.semantic_service.search,
            candidate_request.model_copy(deep=True),
        )

        # Isolate retrieval failures
        keyword = self.collect(
            keyword_future, "keyword"
        )

        semantic = self.collect(
            semantic_future, "semantic"
        )

        if keyword is None and semantic is None:
            raise RetrievalError(
                "All retrieval mechanisms failed"
            )

        return RetrievalResult(
            keyword=keyword,
            semantic=semantic,
            took_ms=round(
                (perf_counter() - start) * 1000,
                2,
            ),
        )

    def test_semantic_failure(retriever, services):

        keyword, semantic = services

        semantic.search.side_effect = RuntimeError(
            "Embedding unavailable"
        )

        result = retriever.retrieve(
            SearchRequest(query="headphones")
        )

        assert result.keyword is not None
        assert result.semantic is None
        assert result.degraded is True


    def test_keyword_failure(retriever, services):

        keyword, semantic = services

        keyword.search.side_effect = RuntimeError(
            "Keyword retrieval unavailable"
        )

        result = retriever.retrieve(
            SearchRequest(query="headphones")
        )

        assert result.keyword is None
        assert result.semantic is not None
        assert result.degraded is True


    def test_both_branches_fail(retriever, services):

        keyword, semantic = services

        keyword.search.side_effect = RuntimeError(
            "OpenSearch unavailable"
        )

        semantic.search.side_effect = RuntimeError(
            "OpenSearch unavailable"
        )

        with pytest.raises(RetrievalError):

            retriever.retrieve(
                SearchRequest(query="headphones")
            )


    def test_empty_results_not_degraded(retriever):

        result = retriever.retrieve(
            SearchRequest(query="headphones")
        )

        assert result.keyword.results == []
        assert result.semantic.results == []
        assert result.degraded is False