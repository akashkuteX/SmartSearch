from decimal import Decimal
from uuid import UUID
from unittest.mock import Mock

import pytest

from backend.app.models.search import (
    SearchRequest,
    SearchResponse,
    SearchHit,
    SearchFilters,
)
from backend.app.search.parallel_retriever import (
    RetrievalResult,
)
from backend.app.search.rank_fusion import (
    ReciprocalRankFusion,
)
from backend.app.search.hybrid_service import (
    HybridSearchService,
)


def make_hit(
    product_id,
    price=1000,
    rating=4.0,
    score=1.0,
):

    return SearchHit(
        product_id=UUID(int=product_id),
        sku=f"SKU-{product_id}",
        title=f"Product {product_id}",
        description="Test product",
        brand="Test Brand",
        price=Decimal(str(price)),
        currency="INR",
        stock=10,
        rating=rating,
        score=score,
    )


def make_response(hits):

    return SearchResponse(
        query="headphones",
        results=hits,
        total=len(hits),
        page=1,
        page_size=100,
        total_pages=1 if hits else 0,
        took_ms=10,
    )


@pytest.fixture
def retriever():

    retriever = Mock()

    retriever.retrieve.return_value = RetrievalResult(
        keyword=make_response([
            make_hit(1, 1500, 4.5, 12.0),
            make_hit(2, 800, 4.2, 10.0),
            make_hit(3, 1000, 4.8, 8.0),
        ]),
        semantic=make_response([
            make_hit(2, 800, 4.2, 0.9),
            make_hit(3, 1000, 4.8, 0.8),
            make_hit(4, 500, 3.9, 0.7),
        ]),
        took_ms=15,
    )

    return retriever


@pytest.fixture
def service(retriever):

    return HybridSearchService(
        retriever,
        ReciprocalRankFusion(),
    )


def test_hybrid_ranking(service):

    response = service.search(
        SearchRequest(query="headphones")
    )

    assert [
        hit.product_id.int for hit in response.results
    ] == [2, 3, 1, 4]


def test_deduplication(service):

    response = service.search(
        SearchRequest(query="headphones")
    )

    ids = [
        hit.product_id for hit in response.results
    ]

    assert len(ids) == len(set(ids))
    assert response.total == 4


def test_fused_score(service):

    response = service.search(
        SearchRequest(query="headphones")
    )

    assert response.results[0].score == pytest.approx(
        1 / 62 + 1 / 61
    )


def test_original_scores_unchanged(
    service, retriever
):

    service.search(
        SearchRequest(query="headphones")
    )

    retrieval = retriever.retrieve.return_value

    assert retrieval.keyword.results[0].score == 12.0
    assert retrieval.semantic.results[0].score == 0.9


def test_price_ascending(service):

    response = service.search(
        SearchRequest(
            query="headphones",
            sort_by="price_asc",
        )
    )

    assert [
        hit.price for hit in response.results
    ] == [500, 800, 1000, 1500]


def test_price_descending(service):

    response = service.search(
        SearchRequest(
            query="headphones",
            sort_by="price_desc",
        )
    )

    assert [
        hit.price for hit in response.results
    ] == [1500, 1000, 800, 500]


def test_rating_sort(service):

    response = service.search(
        SearchRequest(
            query="headphones",
            sort_by="rating",
        )
    )

    assert [
        hit.rating for hit in response.results
    ] == [4.8, 4.5, 4.2, 3.9]


def test_missing_rating_last():

    results = [
        make_hit(1, rating=None),
        make_hit(2, rating=4.0),
        make_hit(3, rating=0.0),
    ]

    sorted_results = HybridSearchService.sort_results(
        results, "rating"
    )

    assert sorted_results[-1].rating is None


def test_pagination(service):

    response = service.search(
        SearchRequest(
            query="headphones",
            page=2,
            page_size=2,
        )
    )

    assert response.total == 4
    assert response.total_pages == 2

    assert [
        hit.product_id.int for hit in response.results
    ] == [1, 4]


def test_filters_forwarded(service, retriever):

    request = SearchRequest(
        query="headphones",
        filters=SearchFilters(
            max_price=1000,
            in_stock=True,
        ),
    )

    service.search(request)

    retriever.retrieve.assert_called_once_with(request)


def test_empty_query(service):

    with pytest.raises(ValueError):
        service.search(
            SearchRequest(query="   ")
        )


def test_candidate_limit(service):

    with pytest.raises(ValueError):
        service.search(
            SearchRequest(
                query="headphones",
                page=11,
                page_size=20,
            )
        )


def test_no_results(service, retriever):

    retriever.retrieve.return_value = RetrievalResult(
        keyword=make_response([]),
        semantic=make_response([]),
        took_ms=5,
    )

    response = service.search(
        SearchRequest(query="headphones")
    )

    assert response.results == []
    assert response.total == 0
    assert response.total_pages == 0


def test_latency_measurement(service):

    response = service.search(
        SearchRequest(query="headphones")
    )

    assert response.took_ms >= 0


def test_partial_final_page(service, retriever):

    retriever.retrieve.return_value = RetrievalResult(
        keyword=make_response([
            make_hit(i) for i in range(1, 101)
        ]),
        semantic=make_response([
            make_hit(i) for i in range(101, 201)
        ]),
        took_ms=10,
    )

    response = service.search(
        SearchRequest(
            query="headphones",
            page=7,
            page_size=30,
        )
    )

    assert response.total == 200
    assert response.total_pages == 7
    assert len(response.results) == 20

def test_keyword_fallback(service, retriever):

    retrieval = retriever.retrieve.return_value
    retrieval.semantic = None

    response = service.search(
        SearchRequest(query="headphones")
    )

    assert response.mode == "keyword"
    assert response.degraded is True
    assert response.total == 3

    assert [
        hit.product_id.int for hit in response.results
    ] == [1, 2, 3]


def test_semantic_fallback(service, retriever):

    retrieval = retriever.retrieve.return_value
    retrieval.keyword = None

    response = service.search(
        SearchRequest(query="headphones")
    )

    assert response.mode == "semantic"
    assert response.degraded is True
    assert response.total == 3

    assert [
        hit.product_id.int for hit in response.results
    ] == [2, 3, 4]


def test_normal_hybrid_metadata(service):

    response = service.search(
        SearchRequest(query="headphones")
    )

    assert response.mode == "hybrid"
    assert response.degraded is False