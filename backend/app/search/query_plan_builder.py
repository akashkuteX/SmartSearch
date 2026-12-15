from typing import Literal

from backend.app.models.query_plan import (
    ExpansionCandidate,
    QueryExecutionPlan,
)
from backend.app.models.query_understanding import (
    QueryUnderstanding,
)
from backend.app.models.search import SearchRequest

from backend.app.search.filter_conflict_detector import (
    FilterConflictDetector,
)


class QueryPlanBuilder:

    def __init__(self):
        self.conflict_detector = FilterConflictDetector()
    def build(
        self,
        request: SearchRequest,
        understanding: QueryUnderstanding,
        alternatives: list[ExpansionCandidate] | None = None,
        strategy: Literal[
            "keyword", "semantic", "hybrid"
        ] = "hybrid",
    ) -> QueryExecutionPlan:

        query = request.query.strip()

        # Reject empty search queries
        if not query:
            raise ValueError("Query cannot be empty")

        # Prevent interpretation reuse across different queries
        if understanding.original_query.strip() != query:
            raise ValueError(
                "Query understanding does not match request"
            )

        # Separate mandatory requirements from preferences
        hard_attributes = [
            attribute.model_copy(deep=True)
            for attribute in understanding.attributes
            if attribute.constraint == "hard"
        ]

        soft_attributes = [
            attribute.model_copy(deep=True)
            for attribute in understanding.attributes
            if attribute.constraint == "soft"
        ]

        # Preserve the original query and explicit filters
        return QueryExecutionPlan(
            original_query=query,
            search_query=query,
            intent=understanding.intent,
            strategy=strategy,
            alternatives=[
                candidate.model_copy(deep=True)
                for candidate in (alternatives or [])
            ],
            filters=request.filters.model_copy(deep=True),
            extracted_filters=(
                understanding.filters.model_copy(deep=True)
            ),
            hard_attributes=hard_attributes,
            soft_attributes=soft_attributes,
            filter_conflicts=self.conflict_detector.detect(
                request.filters,
                understanding.filters,
            ),
        )