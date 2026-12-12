from fastapi import Request

from backend.app.search.keyword_service import (
    KeywordSearchService,
)
from backend.app.storage.search_repository import (
    SearchRepository,
)


def get_keyword_service(
    request: Request,
) -> KeywordSearchService:

    client = request.app.state.search_client

    repository = SearchRepository(client)

    return KeywordSearchService(repository)