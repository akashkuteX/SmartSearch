from unittest.mock import Mock

from backend.app.core.config import settings
from backend.app.storage.semantic_cache_index import (
    build_semantic_cache_mapping,
    create_semantic_cache_index,
)


# Verify local cluster configuration
def test_index_settings():
    mapping = build_semantic_cache_mapping()
    config = mapping["settings"]

    assert config["number_of_shards"] == 1
    assert config["number_of_replicas"] == 0
    assert config["index.knn"] is True
    assert config["index.knn.algo_param.ef_search"] == 100


# Verify vector dimensions
def test_embedding_dimension():
    mapping = build_semantic_cache_mapping()
    embedding = mapping["mappings"]["properties"]["embedding"]

    assert embedding["type"] == "knn_vector"
    assert embedding["dimension"] == 384


# Verify HNSW configuration
def test_hnsw_configuration():
    mapping = build_semantic_cache_mapping()
    method = mapping["mappings"]["properties"]["embedding"]["method"]

    assert method["name"] == "hnsw"
    assert method["engine"] == "faiss"
    assert method["space_type"] == "cosinesimil"
    assert method["parameters"]["m"] == 16
    assert method["parameters"]["ef_construction"] == 128


# Verify required metadata fields
def test_metadata_fields():
    properties = build_semantic_cache_mapping()["mappings"]["properties"]

    for field in [
        "cache_key",
        "normalized_query",
        "version",
        "constraint_signature",
    ]:
        assert properties[field]["type"] == "keyword"

    assert properties["created_at"]["type"] == "date"
    assert properties["expires_at"]["type"] == "date"


# Verify strict mapping
def test_strict_mapping():
    mapping = build_semantic_cache_mapping()

    assert mapping["mappings"]["dynamic"] == "strict"


# Verify payload indexing is disabled
def test_payload_mapping():
    properties = build_semantic_cache_mapping()["mappings"]["properties"]

    assert properties["payload"]["type"] == "object"
    assert properties["payload"]["enabled"] is False


# Verify independent mapping objects
def test_mapping_isolation():
    first = build_semantic_cache_mapping()
    first["settings"]["number_of_shards"] = 10

    second = build_semantic_cache_mapping()

    assert second["settings"]["number_of_shards"] == 1


# Verify new index creation
def test_create_index():
    client = Mock()
    client.indices.exists.return_value = False

    assert create_semantic_cache_index(client)

    client.indices.create.assert_called_once_with(
        index=settings.cache_semantic_index,
        body=build_semantic_cache_mapping(),
    )


# Preserve existing indexes
def test_existing_index():
    client = Mock()
    client.indices.exists.return_value = True

    assert not create_semantic_cache_index(client)

    client.indices.create.assert_not_called()


# Verify custom index names
def test_custom_index_name():
    client = Mock()
    client.indices.exists.return_value = False

    assert create_semantic_cache_index(
        client,
        index_name="test-semantic-cache",
    )

    client.indices.exists.assert_called_once_with(
        index="test-semantic-cache",
    )

    client.indices.create.assert_called_once_with(
        index="test-semantic-cache",
        body=build_semantic_cache_mapping(),
    )