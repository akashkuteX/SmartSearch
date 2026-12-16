from opensearchpy import OpenSearch

from backend.app.core.config import settings
from backend.app.embeddings.embedding_service import (
    EMBEDDING_DIMENSION,
)
from backend.app.storage.vector_index import (
    HNSW_M,
    EF_CONSTRUCTION,
    EF_SEARCH,
)


def build_semantic_cache_mapping() -> dict:
    return {
        "settings": {
            "number_of_shards": 1,
            "number_of_replicas": 0,
            "index.knn": True,
            "index.knn.algo_param.ef_search": EF_SEARCH,
        },
        "mappings": {
            "dynamic": "strict",
            "properties": {
                "cache_key": {
                    "type": "keyword",
                },
                "normalized_query": {
                    "type": "keyword",
                },
                "version": {
                    "type": "keyword",
                },
                "constraint_signature": {
                    "type": "keyword",
                },
                "created_at": {
                    "type": "date",
                },
                "expires_at": {
                    "type": "date",
                },
                "embedding": {
                    "type": "knn_vector",
                    "dimension": EMBEDDING_DIMENSION,
                    "method": {
                        "name": "hnsw",
                        "engine": "faiss",
                        "space_type": "cosinesimil",
                        "parameters": {
                            "m": HNSW_M,
                            "ef_construction": EF_CONSTRUCTION,
                        },
                    },
                },
                "payload": {
                    "type": "object",
                    "enabled": False,
                },
            },
        },
    }


def create_semantic_cache_index(
    client: OpenSearch,
    index_name: str = settings.cache_semantic_index,
) -> bool:

    # Preserve existing cache entries
    if client.indices.exists(index=index_name):
        return False

    client.indices.create(
        index=index_name,
        body=build_semantic_cache_mapping(),
    )

    return True