from opensearchpy import OpenSearch

from backend.app.core.config import settings


def create_search_client() -> OpenSearch:
    return OpenSearch(
        hosts=[settings.opensearch_host],
        http_compress=True,
        timeout=30,
        max_retries=3,
        retry_on_timeout=True,
    )