from uuid import uuid4

import pytest
from opensearchpy import ConflictError

from backend.app.storage.search_client import (
    create_search_client,
)
from backend.app.storage.search_repository import (
    SearchRepository,
    INDEX_ALIAS,
)


@pytest.fixture
def search_repo():
    client = create_search_client()
    repository = SearchRepository(client)

    repository.create_index()

    try:
        yield repository
    finally:
        client.close()


@pytest.fixture
def sample_document(search_repo):
    product_id = str(uuid4())

    document = {
        "product_id": product_id,
        "sku": f"TEST-{product_id}",
        "title": "Wireless Headphones",
        "brand": "Test Brand",
        "price": 99.99,
        "currency": "INR",
        "stock": 10,
        "version": 1,
    }

    try:
        yield document
    finally:
        search_repo.client.delete(
            index=INDEX_ALIAS,
            id=product_id,
            ignore=[404],
            refresh=True,
        )


def test_search_connectivity(search_repo):
    assert search_repo.client.ping()


def test_index_exists(search_repo):
    assert search_repo.client.indices.exists(
        index=INDEX_ALIAS
    )


def test_bulk_index(search_repo, sample_document):
    assert search_repo.bulk_index([sample_document]) == 1

    result = search_repo.get_product(
        sample_document["product_id"]
    )

    assert result["title"] == "Wireless Headphones"
    assert result["version"] == 1


def test_repeated_indexing(search_repo, sample_document):
    search_repo.bulk_index([sample_document])
    search_repo.bulk_index([sample_document])

    result = search_repo.get_product(
        sample_document["product_id"]
    )

    assert result["version"] == 1


def test_newer_version(search_repo, sample_document):
    search_repo.bulk_index([sample_document])

    updated = {
        **sample_document,
        "version": 2,
        "price": 89.99,
    }

    search_repo.bulk_index([updated])

    result = search_repo.get_product(
        sample_document["product_id"]
    )

    assert result["version"] == 2
    assert result["price"] == 89.99


def test_reject_stale_version(search_repo, sample_document):
    newer = {
        **sample_document,
        "version": 2,
    }

    search_repo.bulk_index([newer])

    with pytest.raises(ConflictError):
        search_repo.client.index(
            index=INDEX_ALIAS,
            id=sample_document["product_id"],
            body=sample_document,
            version=1,
            version_type="external_gte",
        )

    result = search_repo.get_product(
        sample_document["product_id"]
    )

    assert result["version"] == 2