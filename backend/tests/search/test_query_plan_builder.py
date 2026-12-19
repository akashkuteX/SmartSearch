from decimal import Decimal
from uuid import uuid4

import pytest

from backend.app.models.query_plan import ExpansionCandidate
from backend.app.models.query_understanding import (
    ExtractedFilters,
    QueryAttribute,
    QueryIntent,
    QueryUnderstanding,
)
from backend.app.models.search import (
    SearchFilters,
    SearchRequest,
)
from backend.app.search.query_plan_builder import (
    QueryPlanBuilder,
)


QUERY = "wireless headphones under 2000 rupees"


@pytest.fixture
def builder():
    return QueryPlanBuilder()


@pytest.fixture
def request_data():
    return SearchRequest(
        query=QUERY,
        filters=SearchFilters(
            max_price=Decimal("1000"),
            in_stock=True,
        ),
    )


@pytest.fixture
def understanding():
    return QueryUnderstanding(
        original_query=QUERY,
        rewritten_query=QUERY,
        intent=QueryIntent.PRODUCT_SEARCH,
        product_type="headphones",
        attributes=[
            QueryAttribute(
                name="connectivity",
                value="wireless",
                constraint="hard",
            ),
        ],
        filters=ExtractedFilters(
            max_price=Decimal("2000"),
            currency="INR",
        ),
    )


def test_build_basic_plan(
    builder, request_data, understanding
):
    plan = builder.build(request_data, understanding)

    assert plan.original_query == QUERY
    assert plan.search_query == QUERY
    assert plan.strategy == "hybrid"
    assert plan.intent == QueryIntent.PRODUCT_SEARCH


def test_preserve_explicit_filters(
    builder, request_data, understanding
):
    plan = builder.build(request_data, understanding)

    assert plan.filters.max_price == Decimal("1000")
    assert plan.filters.in_stock is True


def test_preserve_extracted_filters(
    builder, request_data, understanding
):
    plan = builder.build(request_data, understanding)

    assert (
        plan.extracted_filters.max_price
        == Decimal("2000")
    )
    assert plan.extracted_filters.currency == "INR"


def test_separate_attributes(
    builder, request_data, understanding
):
    understanding.attributes.append(
        QueryAttribute(
            name="color",
            value="black",
            constraint="soft",
        )
    )

    plan = builder.build(request_data, understanding)

    assert len(plan.hard_attributes) == 1
    assert len(plan.soft_attributes) == 1
    assert plan.hard_attributes[0].value == "wireless"
    assert plan.soft_attributes[0].value == "black"


def test_preserve_alternatives(
    builder, request_data, understanding
):
    candidate = ExpansionCandidate(
        product_id=uuid4(),
        title="Bluetooth Headphones",
    )

    plan = builder.build(
        request_data,
        understanding,
        alternatives=[candidate],
    )

    assert plan.alternatives == [candidate]


def test_empty_alternatives(
    builder, request_data, understanding
):
    plan = builder.build(request_data, understanding)

    assert plan.alternatives == []


def test_reject_mismatched_query(
    builder, understanding
):
    request = SearchRequest(query="gaming mouse")

    with pytest.raises(
        ValueError, match="does not match"
    ):
        builder.build(request, understanding)


def test_reject_empty_query(builder, understanding):
    request = SearchRequest(query=" ")

    with pytest.raises(
        ValueError, match="cannot be empty"
    ):
        builder.build(request, understanding)


def test_preserve_original_over_rewrite(
    builder, request_data, understanding
):
    understanding.rewritten_query = "wired headphones"

    plan = builder.build(request_data, understanding)

    assert plan.search_query == QUERY


def test_independent_request_filters(
    builder, request_data, understanding
):
    plan = builder.build(request_data, understanding)

    plan.filters.max_price = Decimal("500")

    assert request_data.filters.max_price == Decimal("1000")


def test_independent_understanding(
    builder, request_data, understanding
):
    plan = builder.build(request_data, understanding)

    plan.extracted_filters.max_price = Decimal("500")
    plan.hard_attributes[0].value = "wired"

    assert (
        understanding.filters.max_price
        == Decimal("2000")
    )
    assert understanding.attributes[0].value == "wireless"


def test_independent_alternatives(
    builder, request_data, understanding
):
    candidate = ExpansionCandidate(
        product_id=uuid4(),
        title="Bluetooth Headphones",
    )

    plan = builder.build(
        request_data,
        understanding,
        alternatives=[candidate],
    )

    plan.alternatives[0].title = "Modified"

    assert candidate.title == "Bluetooth Headphones"


@pytest.mark.parametrize(
    "strategy", ["keyword", "semantic", "hybrid"]
)
def test_supported_strategies(
    builder, request_data, understanding, strategy
):
    plan = builder.build(
        request_data,
        understanding,
        strategy=strategy,
    )

    assert plan.strategy == strategy


def test_deterministic_output(
    builder, request_data, understanding
):
    first = builder.build(request_data, understanding)
    second = builder.build(request_data, understanding)

    assert first.model_dump() == second.model_dump()


def test_normalize_query_whitespace(
    builder, understanding
):
    request = SearchRequest(query=f"  {QUERY}  ")

    plan = builder.build(request, understanding)

    assert plan.original_query == QUERY
    assert plan.search_query == QUERY

def test_plan_exposes_filter_conflicts(
    builder, request_data, understanding
):
    request_data.filters = SearchFilters(
        min_price=Decimal("3000")
    )

    plan = builder.build(request_data, understanding)

    assert plan.filter_conflicts == ["price_range"]
    assert plan.filters.min_price == Decimal("3000")
    assert (
        plan.extracted_filters.max_price
        == Decimal("2000")
    )


def test_plan_without_filter_conflicts(
    builder, request_data, understanding
):
    plan = builder.build(request_data, understanding)

    assert plan.filter_conflicts == []