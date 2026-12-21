from unittest.mock import Mock

import pytest

from pydantic import BaseModel

from backend.app.core.metrics import (
    HttpMetrics,
    current_http_metrics,
)

from backend.app.llm.gateway import LLMGateway

from backend.app.llm.exceptions import (
    LLMTimeoutError,
    LLMConnectionError,
    LLMResponseError,
)

from backend.app.search.query_understanding_service import (
    QueryUnderstandingService,
)


class StructuredResponse(BaseModel):
    value: str


@pytest.fixture
def metrics():

    metrics = HttpMetrics()

    token = current_http_metrics.set(metrics)

    try:
        yield metrics

    finally:
        current_http_metrics.reset(token)


def test_successful_generation(metrics):

    provider = Mock()

    provider.generate.return_value = (
        '{"value": "headphones"}'
    )

    gateway = LLMGateway(provider)

    result = gateway.generate_structured(
        system_prompt="System prompt",
        user_prompt="User prompt",
        response_model=StructuredResponse,
    )

    assert result.value == "headphones"

    total = metrics.registry.get_sample_value(
        "smartsearch_llm_requests_total",
        {"outcome": "success"},
    )

    duration_count = metrics.registry.get_sample_value(
        "smartsearch_llm_duration_seconds_count",
        {"outcome": "success"},
    )

    assert total == 1
    assert duration_count == 1


@pytest.mark.parametrize(
    "error, outcome",
    [
        (LLMTimeoutError, "timeout"),
        (LLMConnectionError, "connection_error"),
        (LLMResponseError, "response_error"),
    ],
)
def test_provider_failures(
    metrics,
    error,
    outcome,
):

    provider = Mock()

    provider.generate.side_effect = error(
        "Test failure"
    )

    gateway = LLMGateway(provider)

    with pytest.raises(error):

        gateway.generate_structured(
            system_prompt="System prompt",
            user_prompt="User prompt",
            response_model=StructuredResponse,
        )

    total = metrics.registry.get_sample_value(
        "smartsearch_llm_requests_total",
        {"outcome": outcome},
    )

    duration_count = metrics.registry.get_sample_value(
        "smartsearch_llm_duration_seconds_count",
        {"outcome": outcome},
    )

    assert total == 1
    assert duration_count == 1


def test_invalid_structured_response(metrics):

    provider = Mock()

    provider.generate.return_value = (
        '{"incorrect_field": "value"}'
    )

    gateway = LLMGateway(provider)

    with pytest.raises(LLMResponseError):

        gateway.generate_structured(
            system_prompt="System prompt",
            user_prompt="User prompt",
            response_model=StructuredResponse,
        )

    total = metrics.registry.get_sample_value(
        "smartsearch_llm_requests_total",
        {"outcome": "response_error"},
    )

    assert total == 1


def test_unexpected_failure(metrics):

    provider = Mock()

    provider.generate.side_effect = RuntimeError(
        "Unexpected error"
    )

    gateway = LLMGateway(provider)

    with pytest.raises(RuntimeError):

        gateway.generate_structured(
            system_prompt="System prompt",
            user_prompt="User prompt",
            response_model=StructuredResponse,
        )

    total = metrics.registry.get_sample_value(
        "smartsearch_llm_requests_total",
        {"outcome": "unexpected_error"},
    )

    assert total == 1


def test_query_understanding_fallback(metrics):

    gateway = Mock()

    gateway.generate_structured.side_effect = (
        LLMTimeoutError("Test timeout")
    )

    service = QueryUnderstandingService(gateway)

    service.fallback = Mock(
        return_value=Mock()
    )

    result = service.understand("headphones")

    assert result is service.fallback.return_value

    service.fallback.assert_called_once_with(
        "headphones",
        None,
    )

    total = metrics.registry.get_sample_value(
        "smartsearch_llm_fallback_total",
        {"operation": "query_understanding"},
    )

    assert total == 1


def test_gateway_without_metrics():

    provider = Mock()

    provider.generate.return_value = (
        '{"value": "headphones"}'
    )

    gateway = LLMGateway(provider)

    result = gateway.generate_structured(
        system_prompt="System prompt",
        user_prompt="User prompt",
        response_model=StructuredResponse,
    )

    assert result.value == "headphones"