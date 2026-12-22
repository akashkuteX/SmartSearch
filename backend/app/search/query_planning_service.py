from typing import Literal

from backend.app.models.query_plan import QueryExecutionPlan
from backend.app.models.query_understanding import (
    QueryUnderstanding,
    QueryIntent,
)
from backend.app.models.search import SearchRequest
from backend.app.search.expansion_candidate_retriever import (
    ExpansionCandidateRetriever,
)
from backend.app.search.query_expansion_service import (
    QueryExpansionService,
)
from backend.app.search.query_plan_builder import QueryPlanBuilder


class QueryPlanningService:

    def __init__(
        self,
        candidate_retriever: ExpansionCandidateRetriever,
        expansion_service: QueryExpansionService,
    ):
        self.candidate_retriever = candidate_retriever
        self.expansion_service = expansion_service
        self.plan_builder = QueryPlanBuilder()

    def plan(
        self,
        request: SearchRequest,
        understanding: QueryUnderstanding,
        strategy: Literal[
            "keyword", "semantic", "hybrid"
        ] = "hybrid",
    ) -> QueryExecutionPlan:

        alternatives = []

        # Expand ambiguous functional needs rather than
        # explicitly identified product searches.
        if understanding.intent == QueryIntent.USE_CASE_SEARCH:
            candidates = self.candidate_retriever.retrieve(
                request
            )

            alternatives = self.expansion_service.expand(
                understanding,
                candidates,
            )

        # Preserve the requested retrieval strategy and filters.
        return self.plan_builder.build(
            request=request,
            understanding=understanding,
            alternatives=alternatives,
            strategy=strategy,
        )