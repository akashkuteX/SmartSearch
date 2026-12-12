from fastapi import Request

from backend.app.search.keyword_service import (
    KeywordSearchService,
)
from backend.app.storage.search_repository import (
    SearchRepository,
)

from backend.app.search.semantic_service import (
    SemanticSearchService,
)


def get_semantic_service(
    request: Request,
) -> SemanticSearchService:

    repository = SearchRepository(
        request.app.state.search_client
    )

    return SemanticSearchService(
        repository,
        request.app.state.embedder,
    )


def get_keyword_service(
    request: Request,
) -> KeywordSearchService:

    client = request.app.state.search_client

    repository = SearchRepository(client)

    return KeywordSearchService(repository)