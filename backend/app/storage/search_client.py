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


def create_readiness_search_client() -> OpenSearch:

    # Readiness checks should fail quickly without retries.
    return OpenSearch(
        hosts=[settings.opensearch_host],
        timeout=settings.readiness_timeout,
        max_retries=0,
        retry_on_timeout=False,
    )