from unittest.mock import Mock
from uuid import UUID

import pytest

from opensearchpy.exceptions import NotFoundError

from backend.app.models.recommendation import RecommendationHit
from backend.app.storage.similarity_repository import (
    SimilarityRepository,
    ProductNotFoundError,
)


SEED_ID = UUID(int=1)
VECTOR = [0.1] * 384


def make_source(product_id=2, stock=10, currency="INR"):

    return {
        "product_id": str(UUID(int=product_id)),
        "sku": f"SKU-{product_id}",
        "title": f"Product {product_id}",
        "description": "Test product",
        "brand": "Test Brand",
        "price": 399,
        "currency": currency,
        "stock": stock,
        "rating": 4.5,
        "image_url": None,
    }


def make_hit(
    product_id=2,
    score=0.9,
    stock=10,
    currency="INR",
):

    return {
        "_source": make_source(
            product_id, stock, currency
        ),
        "_score": score,
    }


@pytest.fixture
def search_repository():

    repository = Mock()

    repository.get_product.return_value = {
        **make_source(1),
        "embedding": VECTOR,
    }

    repository.search.return_value = {
        "hits": {
            "hits": [
                make_hit(2, 0.9),
                make_hit(3, 0.8),
            ]
        }
    }

    return repository


@pytest.fixture
def repository(search_repository):

    return SimilarityRepository(search_repository)


def test_valid_embedding():

    assert SimilarityRepository.is_valid_embedding(
        VECTOR
    )


@pytest.mark.parametrize(
    "vector",
    [
        None,
        [],
        [0.1] * 383,
        [0.1] * 385,
        [0.0] * 384,
        [float("nan")] * 384,
        [float("inf")] * 384,
        ["invalid"] * 384,
    ],
)
def test_invalid_embedding(vector):

    assert not SimilarityRepository.is_valid_embedding(
        vector
    )


def test_query_structure():

    query = SimilarityRepository.build_query(
        SEED_ID,
        VECTOR,
        "INR",
        10,
    )

    knn = query["query"]["knn"]["embedding"]

    assert query["size"] == 10
    assert knn["k"] == 10
    assert knn["vector"] == VECTOR


def test_query_filters():

    query = SimilarityRepository.build_query(
        SEED_ID,
        VECTOR,
        "INR",
        10,
    )

    filters = query["query"]["knn"]["embedding"][
        "filter"
    ]["bool"]

    assert {"term": {"currency": "INR"}} in filters["filter"]

    assert {
        "range": {"stock": {"gt": 0}}
    } in filters["filter"]

    assert {
        "exists": {"field": "embedding"}
    } in filters["filter"]

    assert {
        "term": {"product_id": str(SEED_ID)}
    } in filters["must_not"]


def test_embedding_excluded_from_response():

    query = SimilarityRepository.build_query(
        SEED_ID,
        VECTOR,
        "INR",
        10,
    )

    assert "embedding" not in query["_source"]


@pytest.mark.parametrize("limit", [0, -1, 101])
def test_invalid_limit(repository, limit):

    with pytest.raises(ValueError):
        repository.get_similar(SEED_ID, limit)


def test_invalid_query_vector():

    with pytest.raises(ValueError):
        SimilarityRepository.build_query(
            SEED_ID,
            [],
            "INR",
            10,
        )


def test_similar_products(repository):

    results = repository.get_similar(SEED_ID)

    assert len(results) == 2

    assert all(
        isinstance(hit, RecommendationHit)
        for hit in results
    )

    assert results[0].recommendation_score == 0.9


def test_seed_lookup(repository, search_repository):

    repository.get_similar(SEED_ID)

    search_repository.get_product.assert_called_once_with(
        str(SEED_ID)
    )


def test_missing_seed(repository, search_repository):

    search_repository.get_product.side_effect = NotFoundError(
        404,
        "not_found",
        {"found": False},
    )

    with pytest.raises(ProductNotFoundError):
        repository.get_similar(SEED_ID)


def test_missing_index_propagates(
    repository, search_repository
):

    search_repository.get_product.side_effect = NotFoundError(
        404,
        "index_not_found_exception",
        {
            "error": {
                "type": "index_not_found_exception"
            }
        },
    )

    with pytest.raises(NotFoundError):
        repository.get_similar(SEED_ID)


def test_missing_embedding(
    repository, search_repository
):

    search_repository.get_product.return_value.pop(
        "embedding"
    )

    assert repository.get_similar(SEED_ID) == []

    search_repository.search.assert_not_called()


def test_seed_excluded(repository, search_repository):

    search_repository.search.return_value = {
        "hits": {
            "hits": [
                make_hit(1),
                make_hit(2),
            ]
        }
    }

    results = repository.get_similar(SEED_ID)

    assert [p.product_id.int for p in results] == [2]


def test_out_of_stock_excluded(
    repository, search_repository
):

    search_repository.search.return_value = {
        "hits": {
            "hits": [
                make_hit(2, stock=0),
                make_hit(3, stock=10),
            ]
        }
    }

    results = repository.get_similar(SEED_ID)

    assert [p.product_id.int for p in results] == [3]


def test_currency_mismatch_excluded(
    repository, search_repository
):

    search_repository.search.return_value = {
        "hits": {
            "hits": [
                make_hit(2, currency="USD"),
                make_hit(3, currency="INR"),
            ]
        }
    }

    results = repository.get_similar(SEED_ID)

    assert [p.product_id.int for p in results] == [3]


def test_duplicate_products_excluded(
    repository, search_repository
):

    search_repository.search.return_value = {
        "hits": {
            "hits": [
                make_hit(2),
                make_hit(2),
                make_hit(3),
            ]
        }
    }

    results = repository.get_similar(SEED_ID)

    assert [p.product_id.int for p in results] == [2, 3]


def test_score_ordering(repository, search_repository):

    search_repository.search.return_value = {
        "hits": {
            "hits": [
                make_hit(2, 0.7),
                make_hit(3, 0.9),
                make_hit(4, 0.8),
            ]
        }
    }

    results = repository.get_similar(SEED_ID)

    assert [p.product_id.int for p in results] == [
        3, 4, 2
    ]


def test_deterministic_tie_break(
    repository, search_repository
):

    search_repository.search.return_value = {
        "hits": {
            "hits": [
                make_hit(3, 0.9),
                make_hit(2, 0.9),
            ]
        }
    }

    results = repository.get_similar(SEED_ID)

    assert [p.product_id.int for p in results] == [2, 3]


def test_result_limit(repository):

    results = repository.get_similar(
        SEED_ID,
        limit=1,
    )

    assert len(results) == 1


def test_empty_results(repository, search_repository):

    search_repository.search.return_value = {
        "hits": {"hits": []}
    }

    assert repository.get_similar(SEED_ID) == []