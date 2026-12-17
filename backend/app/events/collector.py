import logging

from backend.app.events.producer import SearchEventProducer
from backend.app.models.events import SearchEvent
from backend.app.models.search import SearchRequest
from backend.app.models.enriched_search import EnrichedSearchResponse


logger = logging.getLogger(__name__)


def collect_search_event(
    producer: SearchEventProducer | None,
    request: SearchRequest,
    response: EnrichedSearchResponse,
    enriched: bool,
    latency_ms: float,
) -> bool:

    # Skip disabled analytics and empty queries
    if producer is None or not request.query.strip():
        return False

    try:
        event = SearchEvent(
            query=request.query,
            filters=request.filters,
            strategy=response.mode,
            enriched=enriched,
            result_count=response.total,
            cache_tier=response.cache_tier,
            latency_ms=latency_ms,
        )

        return producer.publish(event)

    except Exception:
        logger.exception(
            "Search event collection failed"
        )

        return False