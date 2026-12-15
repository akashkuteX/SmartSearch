from backend.app.models.query_plan import QueryExecutionPlan
from backend.app.models.search import SearchResponse


class EnrichedSearchResponse(SearchResponse):
    execution_plan: QueryExecutionPlan | None = None