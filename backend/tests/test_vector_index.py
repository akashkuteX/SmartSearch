from unittest.mock import Mock
from uuid import uuid4

from backend.app.storage.search_client import (
    create_search_client,
)
from backend.app.storage.vector_index import (
    build_vector_mapping,
    create_vector_index,
    VECTOR_INDEX_NAME,
)


def test_vector_dimension():
    mapping = build_vector_mapping()

    embedding = mapping["mappings"]["properties"]["embedding"]

    assert embedding["type"] == "knn_vector"
    assert embedding["dimension"] == 384


def test_hnsw_configuration():
    mapping = build_vector_mapping()

    method = mapping["mappings"]["properties"][
        "embedding"
    ]["method"]

    assert method["name"] == "hnsw"
    assert method["engine"] == "faiss"
    assert method["space_type"] == "cosinesimil"
    assert method["parameters"]["m"] == 16
    assert method["parameters"]["ef_construction"] == 128


def test_keyword_fields_preserved():
    properties = build_vector_mapping()["mappings"][
        "properties"
    ]

    assert properties["title"]["type"] == "text"
    assert properties["description"]["type"] == "text"
    assert properties["brand"]["type"] == "keyword"
    assert "price" in properties
    assert "stock" in properties


def test_embedding_metadata():
    properties = build_vector_mapping()["mappings"][
        "properties"
    ]

    assert properties["embedding_hash"]["type"] == "keyword"
    assert properties["embedding_model"]["type"] == "keyword"
    assert properties["embedding_model_version"]["type"] == "keyword"


def test_create_index():
    client = Mock()
    client.indices.exists.return_value = False

    assert create_vector_index(client) is True

    client.indices.create.assert_called_once_with(
        index=VECTOR_INDEX_NAME,
        body=build_vector_mapping(),
    )


def test_existing_index_not_recreated():
    client = Mock()
    client.indices.exists.return_value = True

    assert create_vector_index(client) is False

    client.indices.create.assert_not_called()


def test_vector_retrieval():
    client = create_search_client()
    index = f"test-vectors-{uuid4().hex[:8]}"

    try:
        client.indices.create(
            index=index,
            body=build_vector_mapping(),
        )

        vectors = {
            "A": [1.0, 0.0] + [0.0] * 382,
            "B": [0.8, 0.6] + [0.0] * 382,
            "C": [0.0, 1.0] + [0.0] * 382,
        }

        for product_id, vector in vectors.items():
            client.index(
                index=index,
                id=product_id,
                body={
                    "title": f"Product {product_id}",
                    "embedding": vector,
                },
            )

        client.indices.refresh(index=index)

        response = client.search(
            index=index,
            body={
                "size": 3,
                "query": {
                    "knn": {
                        "embedding": {
                            "vector": vectors["A"],
                            "k": 3,
                        }
                    }
                },
            },
        )

        ids = [
            hit["_id"]
            for hit in response["hits"]["hits"]
        ]

        assert ids == ["A", "B", "C"]

    finally:
        client.indices.delete(
            index=index,
            ignore=[404],
        )
        client.close()