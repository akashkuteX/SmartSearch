import json

from copy import deepcopy
from opensearchpy import OpenSearch

from backend.app.storage.search_repository import MAPPING_PATH
from backend.app.embeddings.embedding_service import (
    EMBEDDING_DIMENSION,
)


VECTOR_INDEX_NAME = "products_v2"

HNSW_M = 16
EF_CONSTRUCTION = 128
EF_SEARCH = 100


def build_vector_mapping() -> dict:
    mapping = deepcopy(
        json.loads(
            MAPPING_PATH.read_text(encoding="utf-8")
        )
    )

    # Enable approximate vector search
    mapping["settings"]["index.knn"] = True
    mapping["settings"]["index.knn.algo_param.ef_search"] = (
        EF_SEARCH
    )

    properties = mapping["mappings"]["properties"]

    properties["embedding"] = {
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
    }

    properties["embedding_hash"] = {
        "type": "keyword",
    }

    properties["embedding_model"] = {
        "type": "keyword",
    }

    properties["embedding_model_version"] = {
        "type": "keyword",
    }

    return mapping


def create_vector_index(client: OpenSearch) -> bool:

    # Preserve the existing index on repeated execution
    if client.indices.exists(index=VECTOR_INDEX_NAME):
        return False

    client.indices.create(
        index=VECTOR_INDEX_NAME,
        body=build_vector_mapping(),
    )

    return True