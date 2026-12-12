from unittest.mock import Mock

from backend.app.indexing.vector_indexer import (
    VectorIndexer,
)
from backend.app.embeddings.text_builder import (
    ProductTextBuilder,
)
from backend.app.embeddings.embedding_service import (
    MODEL_NAME,
    MODEL_VERSION,
)


VECTOR = [1.0] + [0.0] * 383


def sample_product():
    return {
        "product_id": "product-1",
        "title": "Wireless Headphones",
        "description": "Noise cancelling headphones",
        "category": "Headphones",
        "brand": "Sony",
        "price": 1500,
        "stock": 20,
        "version": 1,
    }


def existing_document(product):
    return {
        "version": product["version"],
        "embedding": VECTOR,
        "embedding_hash": ProductTextBuilder.content_hash(
            product,
            MODEL_NAME,
            MODEL_VERSION,
        ),
        "embedding_model": MODEL_NAME,
        "embedding_model_version": MODEL_VERSION,
    }


def create_indexer(existing=None):
    repository = Mock()
    embedder = Mock()

    repository.get_existing.return_value = (
        existing or {}
    )

    repository.bulk_index.side_effect = len

    embedder.embed_batch.side_effect = (
        lambda texts: [VECTOR for _ in texts]
    )

    return VectorIndexer(repository, embedder)


def test_new_product_generates_embedding():
    indexer = create_indexer()

    stats = indexer.process_batch([
        sample_product()
    ])

    assert stats["generated"] == 1
    assert stats["indexed"] == 1

    indexer.embedder.embed_batch.assert_called_once()


def test_unchanged_product_skipped():
    product = sample_product()

    indexer = create_indexer({
        product["product_id"]: existing_document(product)
    })

    stats = indexer.process_batch([product])

    assert stats["skipped"] == 1
    assert stats["generated"] == 0
    assert stats["indexed"] == 0

    indexer.embedder.embed_batch.assert_not_called()


def test_price_update_reuses_embedding():
    product = sample_product()

    indexer = create_indexer({
        product["product_id"]: existing_document(product)
    })

    product["price"] = 1200
    product["version"] = 2

    stats = indexer.process_batch([product])

    assert stats["reused"] == 1
    assert stats["generated"] == 0
    assert stats["indexed"] == 1

    indexer.embedder.embed_batch.assert_not_called()

    document = (
        indexer.repository.bulk_index.call_args.args[0][0]
    )

    assert document["price"] == 1200
    assert document["embedding"] == VECTOR


def test_description_update_regenerates_embedding():
    product = sample_product()

    indexer = create_indexer({
        product["product_id"]: existing_document(product)
    })

    product["description"] = "Waterproof headphones"
    product["version"] = 2

    stats = indexer.process_batch([product])

    assert stats["generated"] == 1
    assert stats["reused"] == 0


def test_missing_vector_regenerated():
    product = sample_product()

    previous = existing_document(product)
    previous.pop("embedding")

    indexer = create_indexer({
        product["product_id"]: previous
    })

    stats = indexer.process_batch([product])

    assert stats["generated"] == 1


def test_model_version_change_regenerates():
    product = sample_product()

    previous = existing_document(product)
    previous["embedding_model_version"] = "old"

    indexer = create_indexer({
        product["product_id"]: previous
    })

    stats = indexer.process_batch([product])

    assert stats["generated"] == 1


def test_multiple_products_encoded_together():
    first = sample_product()
    second = sample_product()

    second["product_id"] = "product-2"

    indexer = create_indexer()

    stats = indexer.process_batch([
        first,
        second,
    ])

    assert stats["generated"] == 2

    indexer.embedder.embed_batch.assert_called_once()

    texts = (
        indexer.embedder.embed_batch.call_args.args[0]
    )

    assert len(texts) == 2


def test_empty_batch():
    indexer = create_indexer()

    stats = indexer.process_batch([])

    assert stats["processed"] == 0
    assert stats["generated"] == 0
    assert stats["indexed"] == 0

    indexer.embedder.embed_batch.assert_not_called()