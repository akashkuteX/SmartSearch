
from decimal import Decimal
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from opensearchpy.exceptions import (
    ConnectionError as SearchConnectionError,
    ConnectionTimeout,
)

from backend.app.main import app
from backend.app.api.dependencies import (
    get_keyword_service,
    get_semantic_service,
    get_hybrid_service,
    get_query_understanding_service,
)
from backend.app.models.search import (
    SearchResponse,
    SearchHit,
)
from backend.app.models.query_understanding import (
    QueryUnderstanding,
    ExtractedFilters,
)
from backend.app.llm.exceptions import LLMTimeoutError
from backend.app.search.parallel_retriever import (
    RetrievalError,
)
from backend.app.search.query_understanding_service import (
    QueryUnderstandingService,
)


# Standard search API fixture
@pytest.fixture
def api():
    service = Mock()

    service.search.return_value = SearchResponse(
        query="headphones",
        results=[],
        total=0,
        page=1,
        page_size=20,
        total_pages=0,
        took_ms=2,
    )

    previous_overrides = app.dependency_overrides.copy()

    app.dependency_overrides.update({
        get_keyword_service: lambda: service,
        get_semantic_service: lambda: Mock(),
        get_hybrid_service: lambda: Mock(),
        get_query_understanding_service: lambda: Mock(),
    })

    client = TestClient(app)

    try:
        yield client, service

    finally:
        client.close()

        # Restore dependency state
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)


# Enriched search API fixture
@pytest.fixture
def enriched_api():

    gateway = Mock()

    gateway.generate_structured.return_value = (
        QueryUnderstanding(
            original_query="headphones under 2000 rupees",
            rewritten_query="headphones",
            intent="product_search",
            product_type="headphones",
            filters=ExtractedFilters(
                max_price=2000,
                currency="INR",
            ),
        )
    )

    understanding = QueryUnderstandingService(gateway)

    product = SearchHit(
        product_id=uuid4(),
        sku="TEST-001",
        title="Wireless Headphones",
        description="Bluetooth headphones",
        brand="Test Brand",
        price=Decimal("899"),
        currency="INR",
        stock=10,
        rating=4.5,
        score=0.9,
    )

    services = {}

    # Mock each retrieval strategy
    for mode in ["keyword", "semantic", "hybrid"]:

        service = Mock()

        service.search.return_value = SearchResponse(
            query="headphones under 2000 rupees",
            results=[product],
            total=1,
            page=1,
            page_size=20,
            total_pages=1,
            took_ms=10,
            mode=mode,
            degraded=False,
        )

        services[mode] = service

    previous_overrides = app.dependency_overrides.copy()

    app.dependency_overrides.update({
        get_keyword_service: lambda: services["keyword"],
        get_semantic_service: lambda: services["semantic"],
        get_hybrid_service: lambda: services["hybrid"],
        get_query_understanding_service: lambda: understanding,
    })

    client = TestClient(app)

    try:
        yield client, services, gateway

    finally:
        client.close()

        # Restore dependency state
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)


# Verify basic search endpoint
def test_search_endpoint(api):
    client, service = api

    response = client.get(
        "/v1/search?q=headphones"
    )

    assert response.status_code == 200
    assert response.json()["query"] == "headphones"

    service.search.assert_called_once()


# Verify search parameter propagation
def test_search_parameters(api):
    client, service = api

    response = client.get(
        "/v1/search",
        params={
            "q": "headphones",
            "max_price": 2000,
            "in_stock": True,
            "page": 2,
            "page_size": 10,
            "sort_by": "price_asc",
        },
    )

    assert response.status_code == 200

    request = service.search.call_args.args[0]

    assert request.query == "headphones"
    assert request.filters.max_price == 2000
    assert request.filters.in_stock is True
    assert request.page == 2
    assert request.page_size == 10
    assert request.sort_by == "price_asc"


# Handle empty search results
def test_empty_results(api):
    client, _ = api

    response = client.get("/v1/search")

    assert response.status_code == 200
    assert response.json()["results"] == []
    assert response.json()["total"] == 0


# Reject invalid search parameters
@pytest.mark.parametrize(
    "params",
    [
        {"page": 0},
        {"page_size": 101},
        {"min_price": -10},
        {"min_rating": 6},
        {"sort_by": "invalid"},
        {"min_price": 2000, "max_price": 1000},
        {"page": 501, "page_size": 20},
    ],
)
def test_invalid_parameters(api, params):
    client, service = api

    response = client.get(
        "/v1/search",
        params=params,
    )

    assert response.status_code == 422

    service.search.assert_not_called()


# Handle unavailable search service
def test_search_unavailable(api):
    client, service = api

    service.search.side_effect = SearchConnectionError(
        "N/A",
        "Connection refused",
    )

    response = client.get("/v1/search")

    assert response.status_code == 503


# Handle search service timeout
def test_search_timeout(api):
    client, service = api

    service.search.side_effect = ConnectionTimeout(
        "TIMEOUT",
        "Request timed out",
    )

    response = client.get("/v1/search")

    assert response.status_code == 504


# Verify hybrid search routing
def test_hybrid_api(enriched_api):
    client, services, gateway = enriched_api

    hybrid = services["hybrid"]

    hybrid.search.return_value = SearchResponse(
        query="headphones",
        results=[],
        total=0,
        page=1,
        page_size=20,
        total_pages=0,
        took_ms=10,
        mode="hybrid",
        degraded=False,
    )

    response = client.get(
        "/v1/search",
        params={
            "q": "headphones",
            "mode": "hybrid",
        },
    )

    assert response.status_code == 200
    assert response.json()["mode"] == "hybrid"
    assert response.json()["degraded"] is False

    hybrid.search.assert_called_once()
    gateway.generate_structured.assert_not_called()


# Handle complete hybrid retrieval failure
def test_hybrid_api_unavailable(enriched_api):
    client, services, gateway = enriched_api

    hybrid = services["hybrid"]

    hybrid.search.side_effect = RetrievalError(
        "All retrieval mechanisms failed"
    )

    response = client.get(
        "/v1/search",
        params={
            "q": "headphones",
            "mode": "hybrid",
        },
    )

    assert response.status_code == 503

    gateway.generate_structured.assert_not_called()


# Skip LLM on default search
def test_default_search_skips_enrichment(enriched_api):
    client, services, gateway = enriched_api

    response = client.get(
        "/v1/search",
        params={"q": "headphones"},
    )

    assert response.status_code == 200
    assert response.json()["query_understanding"] is None

    gateway.generate_structured.assert_not_called()
    services["keyword"].search.assert_called_once()


# Return validated query interpretation
def test_enriched_search(enriched_api):
    client, _, gateway = enriched_api

    response = client.get(
        "/v1/search",
        params={
            "q": "headphones under 2000 rupees",
            "enrich": True,
        },
    )

    assert response.status_code == 200

    interpretation = response.json()["query_understanding"]

    assert interpretation["intent"] == "product_search"
    assert interpretation["product_type"] == "headphones"
    assert interpretation["filters"]["max_price"] == "2000"
    assert interpretation["filters"]["currency"] == "INR"

    gateway.generate_structured.assert_called_once()


# Preserve retrieval results during enrichment
def test_enrichment_preserves_results(enriched_api):
    client, services, gateway = enriched_api

    params = {
        "q": "headphones under 2000 rupees",
        "mode": "hybrid",
    }

    normal = client.get(
        "/v1/search",
        params=params,
    )

    enriched = client.get(
        "/v1/search",
        params={**params, "enrich": True},
    )

    assert normal.status_code == 200
    assert enriched.status_code == 200

    normal_body = normal.json()
    enriched_body = enriched.json()

    assert normal_body["results"] == enriched_body["results"]
    assert normal_body["total"] == enriched_body["total"]
    assert normal_body["mode"] == enriched_body["mode"]
    assert normal_body["degraded"] == enriched_body["degraded"]

    assert normal_body["query_understanding"] is None
    assert enriched_body["query_understanding"] is not None

    assert services["hybrid"].search.call_count == 2

    gateway.generate_structured.assert_called_once()


# Preserve explicit API filters
def test_enrichment_preserves_filters(enriched_api):
    client, services, _ = enriched_api

    response = client.get(
        "/v1/search",
        params={
            "q": "headphones under 2000 rupees",
            "max_price": 1000,
            "in_stock": True,
            "enrich": True,
        },
    )

    assert response.status_code == 200

    request = services["keyword"].search.call_args.args[0]

    assert request.filters.max_price == Decimal("1000")
    assert request.filters.in_stock is True

    interpretation = response.json()["query_understanding"]

    assert interpretation["filters"]["max_price"] == "2000"


# Continue search after LLM failure
def test_enrichment_fallback(enriched_api):
    client, _, gateway = enriched_api

    gateway.generate_structured.side_effect = LLMTimeoutError(
        "Simulated timeout"
    )

    response = client.get(
        "/v1/search",
        params={
            "q": "headphones under 2000 rupees",
            "mode": "hybrid",
            "enrich": True,
        },
    )

    assert response.status_code == 200

    body = response.json()
    interpretation = body["query_understanding"]

    assert body["total"] == 1
    assert body["mode"] == "hybrid"
    assert body["degraded"] is False

    assert interpretation["intent"] == "unknown"
    assert interpretation["product_type"] is None
    assert interpretation["attributes"] == []
    assert interpretation["filters"]["max_price"] == "2000"
    assert interpretation["filters"]["currency"] == "INR"

    gateway.generate_structured.assert_called_once()


# Skip enrichment for empty queries
@pytest.mark.parametrize("query", ["", "   "])
def test_empty_query_skips_enrichment(enriched_api, query):
    client, _, gateway = enriched_api

    response = client.get(
        "/v1/search",
        params={
            "q": query,
            "enrich": True,
        },
    )

    assert response.status_code == 200
    assert response.json()["query_understanding"] is None

    gateway.generate_structured.assert_not_called()


# Support enrichment across retrieval modes
@pytest.mark.parametrize(
    "mode",
    ["keyword", "semantic", "hybrid"],
)
def test_enrichment_all_modes(enriched_api, mode):
    client, services, gateway = enriched_api

    response = client.get(
        "/v1/search",
        params={
            "q": "headphones under 2000 rupees",
            "mode": mode,
            "enrich": True,
        },
    )

    assert response.status_code == 200
    assert response.json()["mode"] == mode
    assert response.json()["query_understanding"] is not None

    services[mode].search.assert_called_once()
    gateway.generate_structured.assert_called_once()


# Skip LLM when request validation fails
def test_invalid_enriched_request(enriched_api):
    client, services, gateway = enriched_api

    response = client.get(
        "/v1/search",
        params={
            "q": "headphones",
            "min_price": 2000,
            "max_price": 1000,
            "enrich": True,
        },
    )

    assert response.status_code == 422

    gateway.generate_structured.assert_not_called()
    services["keyword"].search.assert_not_called()
