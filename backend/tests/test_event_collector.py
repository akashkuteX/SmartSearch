from unittest.mock import Mock

import pytest

from backend.app.events.collector import collect_search_event
from backend.app.models.events import SearchEvent
from backend.app.models.search import SearchRequest, SearchFilters
from backend.app.models.enriched_search import EnrichedSearchResponse
from backend.app.models.cache import CacheTier


@pytest.fixture
def producer():
    client = Mock()
    client.publish.return_value = True
    return client


@pytest.fixture
def request_data():
    return SearchRequest(
        query="wireless headphones",
        filters=SearchFilters(
            max_price=2000,
            in_stock=True,
        ),
    )


@pytest.fixture
def response():
    return EnrichedSearchResponse(
        query="wireless headphones",
        results=[],
        total=20,
        page=1,
        page_size=20,
        total_pages=1,
        took_ms=150,
        mode="hybrid",
        cache_tier=CacheTier.L1,
    )


def test_collect_event(producer, request_data, response):
    assert collect_search_event(
        producer,
        request_data,
        response,
        True,
        162.25,
    ) is True

    producer.publish.assert_called_once()

    event = producer.publish.call_args.args[0]

    assert isinstance(event, SearchEvent)
    assert event.query == request_data.query
    assert event.filters == request_data.filters
    assert event.strategy == "hybrid"
    assert event.result_count == 20
    assert event.enriched is True
    assert event.cache_tier == CacheTier.L1
    assert event.latency_ms == 162.25


def test_disabled_producer(request_data, response):
    assert collect_search_event(
        None,
        request_data,
        response,
        False,
        100,
    ) is False


@pytest.mark.parametrize("query", ["", " ", "   "])
def test_empty_query(producer, response, query):
    request = SearchRequest(query=query)

    assert collect_search_event(
        producer,
        request,
        response,
        False,
        100,
    ) is False

    producer.publish.assert_not_called()


def test_publish_failure(producer, request_data, response):
    producer.publish.return_value = False

    assert collect_search_event(
        producer,
        request_data,
        response,
        False,
        100,
    ) is False


def test_producer_exception(producer, request_data, response):
    producer.publish.side_effect = RuntimeError(
        "Kafka unavailable"
    )

    assert collect_search_event(
        producer,
        request_data,
        response,
        False,
        100,
    ) is False


def test_non_enriched_search(producer, request_data, response):
    response.cache_tier = None

    collect_search_event(
        producer,
        request_data,
        response,
        False,
        100,
    )

    event = producer.publish.call_args.args[0]

    assert event.enriched is False
    assert event.cache_tier is None


def test_zero_results(producer, request_data, response):
    response.total = 0
    response.total_pages = 0

    collect_search_event(
        producer,
        request_data,
        response,
        False,
        100,
    )

    event = producer.publish.call_args.args[0]

    assert event.result_count == 0


@pytest.mark.parametrize(
    "strategy",
    ["keyword", "semantic", "hybrid"],
)
def test_retrieval_strategy(
    producer,
    request_data,
    response,
    strategy,
):
    response.mode = strategy

    collect_search_event(
        producer,
        request_data,
        response,
        False,
        100,
    )

    event = producer.publish.call_args.args[0]

    assert event.strategy == strategy


def test_invalid_latency(producer, request_data, response):
    assert collect_search_event(
        producer,
        request_data,
        response,
        False,
        -1,
    ) is False

    producer.publish.assert_not_called()