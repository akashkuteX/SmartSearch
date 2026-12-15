import json
from unittest.mock import Mock
from uuid import uuid4

import pytest

from backend.app.llm.exceptions import (
    LLMConnectionError,
    LLMResponseError,
    LLMTimeoutError,
)
from backend.app.llm.prompts.query_expansion import (
    SYSTEM_PROMPT,
)
from backend.app.models.query_plan import (
    ExpansionCandidate,
    ExpansionSelection,
)
from backend.app.models.query_understanding import (
    QueryIntent,
    QueryUnderstanding,
)
from backend.app.search.query_expansion_service import (
    QueryExpansionService,
)


@pytest.fixture
def gateway():
    return Mock()


@pytest.fixture
def service(gateway):
    return QueryExpansionService(gateway)


@pytest.fixture
def understanding():
    return QueryUnderstanding(
        original_query="wireless headphones",
        rewritten_query="wireless headphones",
        intent=QueryIntent.PRODUCT_SEARCH,
        product_type="headphones",
    )


@pytest.fixture
def candidates():
    return [
        ExpansionCandidate(
            product_id=uuid4(),
            title="Wired Headphones",
            score=0.95,
        ),
        ExpansionCandidate(
            product_id=uuid4(),
            title="Bluetooth Headphones",
            score=0.85,
        ),
        ExpansionCandidate(
            product_id=uuid4(),
            title="Wireless Earbuds",
            score=0.75,
        ),
    ]


def test_valid_selection(
    service, gateway, understanding, candidates
):
    gateway.generate_structured.return_value = (
        ExpansionSelection(
            selected_product_ids=[
                candidates[1].product_id,
                candidates[2].product_id,
            ]
        )
    )

    result = service.expand(
        understanding, candidates
    )

    assert result == [candidates[1], candidates[2]]


def test_preserve_selection_order(
    service, gateway, understanding, candidates
):
    gateway.generate_structured.return_value = (
        ExpansionSelection(
            selected_product_ids=[
                candidates[2].product_id,
                candidates[1].product_id,
            ]
        )
    )

    result = service.expand(
        understanding, candidates
    )

    assert result == [candidates[2], candidates[1]]


def test_empty_selection(
    service, gateway, understanding, candidates
):
    gateway.generate_structured.return_value = (
        ExpansionSelection()
    )

    assert service.expand(
        understanding, candidates
    ) == []


def test_skip_empty_candidates(
    service, gateway, understanding
):
    assert service.expand(understanding, []) == []

    gateway.generate_structured.assert_not_called()


def test_skip_unknown_intent(
    service, gateway, understanding, candidates
):
    understanding.intent = QueryIntent.UNKNOWN

    assert service.expand(
        understanding, candidates
    ) == []

    gateway.generate_structured.assert_not_called()


def test_reject_unknown_product_id(
    service, gateway, understanding, candidates
):
    gateway.generate_structured.return_value = (
        ExpansionSelection(
            selected_product_ids=[uuid4()]
        )
    )

    assert service.expand(
        understanding, candidates
    ) == []


def test_reject_partially_invalid_selection(
    service, gateway, understanding, candidates
):
    gateway.generate_structured.return_value = (
        ExpansionSelection(
            selected_product_ids=[
                candidates[1].product_id,
                uuid4(),
            ]
        )
    )

    assert service.expand(
        understanding, candidates
    ) == []


@pytest.mark.parametrize(
    "exception",
    [
        LLMConnectionError,
        LLMTimeoutError,
        LLMResponseError,
    ],
)
def test_llm_failure_fallback(
    service, gateway, understanding,
    candidates, exception
):
    gateway.generate_structured.side_effect = (
        exception("LLM unavailable")
    )

    assert service.expand(
        understanding, candidates
    ) == []


def test_no_retry_on_failure(
    service, gateway, understanding, candidates
):
    gateway.generate_structured.side_effect = (
        LLMTimeoutError("Timeout")
    )

    service.expand(understanding, candidates)

    gateway.generate_structured.assert_called_once()


def test_unexpected_error_propagates(
    service, gateway, understanding, candidates
):
    gateway.generate_structured.side_effect = (
        RuntimeError("Unexpected error")
    )

    with pytest.raises(
        RuntimeError, match="Unexpected error"
    ):
        service.expand(understanding, candidates)


def test_gateway_contract(
    service, gateway, understanding, candidates
):
    gateway.generate_structured.return_value = (
        ExpansionSelection()
    )

    service.expand(understanding, candidates)

    arguments = (
        gateway.generate_structured.call_args.kwargs
    )

    assert arguments["system_prompt"] == SYSTEM_PROMPT

    assert (
        arguments["response_model"]
        is ExpansionSelection
    )

    payload = json.loads(arguments["user_prompt"])

    assert payload["query"] == "wireless headphones"
    assert len(payload["candidates"]) == 3


def test_independent_selected_products(
    service, gateway, understanding, candidates
):
    gateway.generate_structured.return_value = (
        ExpansionSelection(
            selected_product_ids=[
                candidates[1].product_id
            ]
        )
    )

    result = service.expand(
        understanding, candidates
    )

    result[0].title = "Modified"

    assert candidates[1].title == "Bluetooth Headphones"


def test_use_case_expansion(
    service, gateway, understanding, candidates
):
    understanding.intent = QueryIntent.USE_CASE_SEARCH

    gateway.generate_structured.return_value = (
        ExpansionSelection(
            selected_product_ids=[
                candidates[1].product_id
            ]
        )
    )

    assert service.expand(
        understanding, candidates
    ) == [candidates[1]]


def test_reject_duplicate_candidate_input(
    service, gateway, understanding, candidates
):
    with pytest.raises(
        ValueError, match="Duplicate candidate IDs"
    ):
        service.expand(
            understanding,
            [candidates[0], candidates[0]],
        )

    gateway.generate_structured.assert_not_called()


def test_reject_excess_candidate_input(
    service, gateway, understanding
):
    candidates = [
        ExpansionCandidate(
            product_id=uuid4(),
            title=f"Product {i}",
        )
        for i in range(11)
    ]

    with pytest.raises(
        ValueError, match="Too many expansion candidates"
    ):
        service.expand(understanding, candidates)

    gateway.generate_structured.assert_not_called()