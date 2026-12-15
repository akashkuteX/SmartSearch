from backend.app.models.query_plan import (
    ExpansionCandidate,
    MAX_EXPANSION_CANDIDATES,
)
from backend.app.models.search import SearchRequest
from backend.app.search.semantic_service import (
    SemanticSearchService,
)


MAX_DESCRIPTION_LENGTH = 200
MAX_TITLE_LENGTH = 200


class ExpansionCandidateRetriever:

    def __init__(
        self,
        semantic_service: SemanticSearchService,
    ):
        self.semantic_service = semantic_service

    def retrieve(
        self,
        request: SearchRequest,
    ) -> list[ExpansionCandidate]:

        query = request.query.strip()

        # Skip empty queries
        if not query:
            return []

        # Build an independent internal search request
        candidate_request = request.model_copy(
            deep=True,
            update={
                "query": query,
                "page": 1,
                "page_size": MAX_EXPANSION_CANDIDATES,
                "sort_by": "relevance",
            },
        )

        response = self.semantic_service.search(
            candidate_request
        )

        candidates: list[ExpansionCandidate] = []
        seen = set()

        for hit in response.results:

            # Skip duplicate products
            if hit.product_id in seen:
                continue

            title = hit.title.strip()

            if not title:
                continue

            seen.add(hit.product_id)

            # Reduce the LLM context size
            candidates.append(
                ExpansionCandidate(
                    product_id=hit.product_id,
                    title=title[:MAX_TITLE_LENGTH],
                    description=hit.description.strip()[
                        :MAX_DESCRIPTION_LENGTH
                    ],
                    score=hit.score,
                )
            )

            # Enforce the candidate limit
            if len(candidates) >= MAX_EXPANSION_CANDIDATES:
                break

        return candidates