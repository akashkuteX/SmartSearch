from backend.app.models.search import SearchRequest
from backend.app.search.query_builder import QueryBuilder
from backend.app.embeddings.embedding_service import (
    EMBEDDING_DIMENSION,
)


SEMANTIC_CANDIDATE_LIMIT = 100


class SemanticQueryBuilder:

    @classmethod
    def build(
        cls,
        request: SearchRequest,
        vector: list[float],
    ) -> dict:

        if len(vector) != EMBEDDING_DIMENSION:
            raise ValueError("Invalid embedding dimension")

        filters = QueryBuilder.build_filters(request)

        filters.append({
            "exists": {
                "field": "embedding"
            }
        })

        # Apply filters during vector retrieval
        return {
            "size": SEMANTIC_CANDIDATE_LIMIT,
            "_source": {
                "excludes": [
                    "embedding",
                    "embedding_hash",
                    "embedding_model",
                    "embedding_model_version",
                ]
            },
            "query": {
                "knn": {
                    "embedding": {
                        "vector": vector,
                        "k": SEMANTIC_CANDIDATE_LIMIT,
                        "filter": {
                            "bool": {
                                "filter": filters
                            }
                        },
                    }
                }
            },
        }