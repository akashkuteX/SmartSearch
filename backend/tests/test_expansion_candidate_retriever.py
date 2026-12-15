from decimal import Decimal
from unittest.mock import Mock
from uuid import uuid4

import pytest

from backend.app.models.search import (
    SearchFilters,
    SearchHit,
    SearchRequest,
    SearchResponse,
)
from backend.app.search.expansion_candidate_retriever import (
    ExpansionCandidateRetriever,
)


QUERY = "something to charge my phone while travelling"


def make_hit(**kwargs):
    data = {
        "product_id": uuid4(),
        "sku": "TEST-001",
        "title": "Portable Power Bank",
        "description": "Portable charging device",
        "brand": "Test Brand",
        "price": Decimal("999"),
        "currency": "INR",
        "stock": 10,
        "rating": 4.5,
        "score": 0.85,
    }

    data.update(kwargs)

    return SearchHit(**data)


def make_response(hits):
    return SearchResponse(
        query=QUERY,
        results=hits,
        total=len(hits),
        page=1,
        page_size=10,
        total_pages=(len(hits) + 9) // 10,
        took_ms=10,
        mode="semantic",
    )


@pytest.fixture
def semantic_service():
    service = Mock()
    service.search.return_value = make_response(
        [make_hit()]
    )

    return service


@pytest.fixture
def retriever(semantic_service):
    return ExpansionCandidateRetriever(
        semantic_service
    )


def test_retrieve_candidates(retriever):
    candidates = retriever.retrieve(
        SearchRequest(query=QUERY)
    )

    assert len(candidates) == 1
    assert candidates[0].title == "Portable Power Bank"
    assert candidates[0].score == 0.85


def test_preserve_product_id(
    retriever, semantic_service
):
    hit = make_hit()

    semantic_service.search.return_value = (
        make_response([hit])
    )

    candidates = retriever.retrieve(
        SearchRequest(query=QUERY)
    )

    assert candidates[0].product_id == hit.product_id


def test_internal_pagination(
    retriever, semantic_service
):
    request = SearchRequest(
        query=QUERY,
        page=3,
        page_size=20,
        sort_by="price_asc",
    )

    retriever.retrieve(request)

    internal = semantic_service.search.call_args.args[0]

    assert internal.page == 1
    assert internal.page_size == 10
    assert internal.sort_by == "relevance"


def test_preserve_filters(
    retriever, semantic_service
):
    request = SearchRequest(
        query=QUERY,
        filters=SearchFilters(
            max_price=Decimal("1000"),
            in_stock=True,
            min_rating=4.0,
        ),
    )

    retriever.retrieve(request)

    internal = semantic_service.search.call_args.args[0]

    assert internal.filters == request.filters
    assert internal.filters is not request.filters


def test_original_request_unchanged(retriever):
    request = SearchRequest(
        query=QUERY,
        page=3,
        page_size=20,
        sort_by="price_desc",
    )

    before = request.model_dump()

    retriever.retrieve(request)

    assert request.model_dump() == before


@pytest.mark.parametrize("query", ["", "   "])
def test_skip_empty_query(
    retriever, semantic_service, query
):
    candidates = retriever.retrieve(
        SearchRequest(query=query)
    )

    assert candidates == []
    semantic_service.search.assert_not_called()


def test_empty_results(
    retriever, semantic_service
):
    semantic_service.search.return_value = (
        make_response([])
    )

    assert retriever.retrieve(
        SearchRequest(query=QUERY)
    ) == []


def test_deduplicate_products(
    retriever, semantic_service
):
    hit = make_hit()

    semantic_service.search.return_value = (
        make_response([hit, hit])
    )

    candidates = retriever.retrieve(
        SearchRequest(query=QUERY)
    )

    assert len(candidates) == 1


def test_candidate_limit(
    retriever, semantic_service
):
    semantic_service.search.return_value = (
        make_response(
            [make_hit() for _ in range(15)]
        )
    )

    candidates = retriever.retrieve(
        SearchRequest(query=QUERY)
    )

    assert len(candidates) == 10


def test_description_truncation(
    retriever, semantic_service
):
    semantic_service.search.return_value = (
        make_response([
            make_hit(description="a" * 1000)
        ])
    )

    candidates = retriever.retrieve(
        SearchRequest(query=QUERY)
    )

    assert len(candidates[0].description) == 200


def test_title_truncation(
    retriever, semantic_service
):
    semantic_service.search.return_value = (
        make_response([
            make_hit(title="a" * 500)
        ])
    )

    candidates = retriever.retrieve(
        SearchRequest(query=QUERY)
    )

    assert len(candidates[0].title) == 200


def test_preserve_candidate_order(
    retriever, semantic_service
):
    hits = [
        make_hit(score=0.95),
        make_hit(score=0.85),
        make_hit(score=0.75),
    ]

    semantic_service.search.return_value = (
        make_response(hits)
    )

    candidates = retriever.retrieve(
        SearchRequest(query=QUERY)
    )

    assert [
        candidate.product_id
        for candidate in candidates
    ] == [
        hit.product_id for hit in hits
    ]


def test_normalize_query(
    retriever, semantic_service
):
    retriever.retrieve(
        SearchRequest(query=f"  {QUERY}  ")
    )

    internal = semantic_service.search.call_args.args[0]

    assert internal.query == QUERY


def test_retrieval_failure(
    retriever, semantic_service
):
    semantic_service.search.side_effect = (
        RuntimeError("Search unavailable")
    )

    with pytest.raises(
        RuntimeError, match="Search unavailable"
    ):
        retriever.retrieve(
            SearchRequest(query=QUERY)
        )