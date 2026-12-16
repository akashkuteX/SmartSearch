from backend.app.models.cache import CacheTier
from backend.app.models.query_plan import QueryExecutionPlan
from backend.app.models.search import SearchResponse


class EnrichedSearchResponse(SearchResponse):

    execution_plan: QueryExecutionPlan | None = None

    cache_tier: CacheTier | None = None

    cache_similarity: float | None = None