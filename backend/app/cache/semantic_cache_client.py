from opensearchpy import OpenSearch

from backend.app.core.config import settings


def create_semantic_cache_client() -> OpenSearch:
    return OpenSearch(
        hosts=[settings.opensearch_host],
        http_compress=True,
        timeout=0.5,
        max_retries=0,
        retry_on_timeout=False,
    )