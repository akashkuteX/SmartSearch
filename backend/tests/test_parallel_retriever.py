from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import Mock

import pytest

from backend.app.models.search import (
    SearchRequest,
    SearchResponse,
    SearchFilters,
)
from backend.app.search.parallel_retriever import (
    ParallelRetriever,
    CANDIDATE_LIMIT,
    RetrievalError,
)


def make_response(query="headphones"):

    return SearchResponse(
        query=query,
        results=[],
        total=0,
        page=1,
        page_size=CANDIDATE_LIMIT,
        total_pages=0,
        took_ms=10,
    )


@pytest.fixture
def services():

    keyword = Mock()
    semantic = Mock()

    keyword.search.return_value = make_response()
    semantic.search.return_value = make_response()

    return keyword, semantic


@pytest.fixture
def retriever(services):

    keyword, semantic = services

    with ThreadPoolExecutor(max_workers=2) as executor:

        yield ParallelRetriever(
            keyword,
            semantic,
            executor,
        )


def test_both_services_called(retriever, services):

    keyword, semantic = services

    retriever.retrieve(
        SearchRequest(query="headphones")
    )

    keyword.search.assert_called_once()
    semantic.search.assert_called_once()


def test_returns_both_responses(retriever, services):

    keyword, semantic = services

    result = retriever.retrieve(
        SearchRequest(query="headphones")
    )

    assert result.keyword is keyword.search.return_value
    assert result.semantic is semantic.search.return_value


def test_candidate_depth(retriever, services):

    retriever.retrieve(
        SearchRequest(
            query="headphones",
            page=2,
            page_size=10,
        )
    )

    for service in services:

        request = service.search.call_args.args[0]

        assert request.page == 1
        assert request.page_size == CANDIDATE_LIMIT


def test_relevance_sorting(retriever, services):

    retriever.retrieve(
        SearchRequest(
            query="headphones",
            sort_by="price_asc",
        )
    )

    for service in services:

        request = service.search.call_args.args[0]

        assert request.sort_by == "relevance"


def test_filters_preserved(retriever, services):

    filters = SearchFilters(
        max_price=1000,
        in_stock=True,
    )

    retriever.retrieve(
        SearchRequest(
            query="headphones",
            filters=filters,
        )
    )

    for service in services:

        request = service.search.call_args.args[0]

        assert request.filters == filters


def test_original_request_unchanged(retriever):

    request = SearchRequest(
        query="headphones",
        page=3,
        page_size=20,
        sort_by="price_desc",
    )

    retriever.retrieve(request)

    assert request.page == 3
    assert request.page_size == 20
    assert request.sort_by == "price_desc"


def test_independent_request_objects(
    retriever, services
):

    keyword, semantic = services

    retriever.retrieve(
        SearchRequest(query="headphones")
    )

    first = keyword.search.call_args.args[0]
    second = semantic.search.call_args.args[0]

    assert first is not second
    assert first.filters is not second.filters


def test_concurrent_execution(retriever, services):

    keyword, semantic = services

    barrier = Barrier(2, timeout=5)

    def search(request):

        # Both workers must reach this point
        barrier.wait()

        return make_response(request.query)

    keyword.search.side_effect = search
    semantic.search.side_effect = search

    result = retriever.retrieve(
        SearchRequest(query="headphones")
    )

    assert result.keyword.query == "headphones"
    assert result.semantic.query == "headphones"


def test_latency_measurement(retriever):

    result = retriever.retrieve(
        SearchRequest(query="headphones")
    )

    assert result.took_ms >= 0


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