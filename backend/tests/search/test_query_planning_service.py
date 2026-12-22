from unittest.mock import Mock
from uuid import uuid4

import pytest

from backend.app.models.query_plan import ExpansionCandidate
from backend.app.models.query_understanding import (
    QueryIntent,
    QueryUnderstanding,
)
from backend.app.models.search import (
    SearchFilters,
    SearchRequest,
)
from backend.app.search.query_planning_service import (
    QueryPlanningService,
)


@pytest.fixture
def retriever():
    return Mock()


@pytest.fixture
def expansion_service():
    return Mock()


@pytest.fixture
def service(retriever, expansion_service):
    return QueryPlanningService(
        candidate_retriever=retriever,
        expansion_service=expansion_service,
    )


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
            title="Sony Wireless Headphones",
        ),
        ExpansionCandidate(
            product_id=uuid4(),
            title="HP Wired Headphones",
        ),
    ]


def test_complete_planning_pipeline(
    service,
    retriever,
    expansion_service,
    request_data,
    understanding,
    candidates,
):  
    understanding = understanding.model_copy(
    update={"intent": QueryIntent.USE_CASE_SEARCH}
)
    retriever.retrieve.return_value = candidates
    expansion_service.expand.return_value = [candidates[0]]
    

    plan = service.plan(
        request_data,
        understanding,
    )

    assert plan.alternatives == [candidates[0]]
    assert plan.original_query == request_data.query
    assert plan.search_query == request_data.query

    retriever.retrieve.assert_called_once_with(
        request_data
    )

    expansion_service.expand.assert_called_once_with(
        understanding,
        candidates,
    )


def test_preserve_explicit_filters(
    service,
    retriever,
    expansion_service,
    request_data,
    understanding,
):
    retriever.retrieve.return_value = []
    expansion_service.expand.return_value = []

    plan = service.plan(
        request_data,
        understanding,
    )

    assert plan.filters == request_data.filters
    assert plan.filters.max_price == 2000
    assert plan.filters.in_stock is True


def test_unknown_intent_skips_expansion(
    service,
    retriever,
    expansion_service,
    request_data,
    understanding,
):
    understanding.intent = QueryIntent.UNKNOWN

    plan = service.plan(
        request_data,
        understanding,
    )

    assert plan.alternatives == []

    retriever.retrieve.assert_not_called()
    expansion_service.expand.assert_not_called()


def test_empty_alternatives(
    service,
    retriever,
    expansion_service,
    request_data,
    understanding,
    candidates,
):
    retriever.retrieve.return_value = candidates
    expansion_service.expand.return_value = []

    plan = service.plan(
        request_data,
        understanding,
    )

    assert plan.alternatives == []
    assert plan.search_query == request_data.query


@pytest.mark.parametrize(
    "strategy",
    ["keyword", "semantic", "hybrid"],
)
def test_preserve_strategy(
    service,
    retriever,
    expansion_service,
    request_data,
    understanding,
    strategy,
):
    retriever.retrieve.return_value = []
    expansion_service.expand.return_value = []

    plan = service.plan(
        request_data,
        understanding,
        strategy=strategy,
    )

    assert plan.strategy == strategy


def test_retrieval_failure_propagates(
    service,
    retriever,
    expansion_service,
    request_data,
    understanding,
):
    understanding = understanding.model_copy(
        update={"intent": QueryIntent.USE_CASE_SEARCH}
    )

    retriever.retrieve.side_effect = RuntimeError(
        "Retrieval unavailable"
    )

    with pytest.raises(RuntimeError):
        service.plan(
            request_data,
            understanding,
        )

def test_product_search_skips_expansion(
    service,
    retriever,
    expansion_service,
    request_data,
    understanding,
):
    assert understanding.intent == QueryIntent.PRODUCT_SEARCH

    plan = service.plan(
        request_data,
        understanding,
    )

    assert plan.alternatives == []
    assert plan.intent == QueryIntent.PRODUCT_SEARCH
    assert plan.filters == request_data.filters

    retriever.retrieve.assert_not_called()
    expansion_service.expand.assert_not_called()