from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from backend.app.models.query_plan import (
    ExpansionCandidate,
    ExpansionSelection,
    QueryExecutionPlan,
)
from backend.app.models.query_understanding import (
    ExtractedFilters,
    QueryAttribute,
    QueryIntent,
)
from backend.app.models.search import SearchFilters


def make_candidate():
    return ExpansionCandidate(
        product_id=uuid4(),
        title="Portable Power Bank",
        description="Portable charging device",
        score=0.85,
    )


def make_plan(**kwargs):
    data = {
        "original_query": "charge my phone while travelling",
        "search_query": "charge my phone while travelling",
    }

    data.update(kwargs)

    return QueryExecutionPlan(**data)


def test_valid_candidate():
    candidate = make_candidate()

    assert candidate.title == "Portable Power Bank"
    assert candidate.score == 0.85


def test_candidate_invalid_uuid():
    with pytest.raises(ValidationError):
        ExpansionCandidate(
            product_id="invalid",
            title="Power Bank",
        )


def test_candidate_empty_title():
    with pytest.raises(ValidationError):
        ExpansionCandidate(
            product_id=uuid4(),
            title=" ",
        )


def test_candidate_description_limit():
    with pytest.raises(ValidationError):
        ExpansionCandidate(
            product_id=uuid4(),
            title="Power Bank",
            description="a" * 501,
        )


def test_valid_selection():
    product_ids = [uuid4(), uuid4()]

    selection = ExpansionSelection(
        selected_product_ids=product_ids
    )

    assert selection.selected_product_ids == product_ids


def test_empty_selection():
    selection = ExpansionSelection()

    assert selection.selected_product_ids == []


def test_selection_limit():
    with pytest.raises(ValidationError):
        ExpansionSelection(
            selected_product_ids=[
                uuid4() for _ in range(4)
            ]
        )


def test_duplicate_selection():
    product_id = uuid4()

    with pytest.raises(ValidationError):
        ExpansionSelection(
            selected_product_ids=[
                product_id,
                product_id,
            ]
        )


def test_default_execution_plan():
    plan = make_plan()

    assert plan.strategy == "hybrid"
    assert plan.intent == QueryIntent.UNKNOWN
    assert plan.alternatives == []
    assert plan.hard_attributes == []
    assert plan.soft_attributes == []


def test_plan_with_alternatives():
    candidate = make_candidate()

    plan = make_plan(alternatives=[candidate])

    assert plan.alternatives == [candidate]


def test_plan_alternative_limit():
    with pytest.raises(ValidationError):
        make_plan(
            alternatives=[
                make_candidate() for _ in range(4)
            ]
        )


def test_plan_duplicate_alternatives():
    candidate = make_candidate()

    with pytest.raises(ValidationError):
        make_plan(
            alternatives=[candidate, candidate]
        )


def test_plan_preserves_separate_filters():
    plan = make_plan(
        filters=SearchFilters(
            max_price=Decimal("1000")
        ),
        extracted_filters=ExtractedFilters(
            max_price=Decimal("2000"),
            currency="INR",
        ),
    )

    assert plan.filters.max_price == Decimal("1000")
    assert (
        plan.extracted_filters.max_price
        == Decimal("2000")
    )


def test_plan_valid_attributes():
    hard = QueryAttribute(
        name="connectivity",
        value="wireless",
        constraint="hard",
    )

    soft = QueryAttribute(
        name="color",
        value="black",
        constraint="soft",
    )

    plan = make_plan(
        hard_attributes=[hard],
        soft_attributes=[soft],
    )

    assert plan.hard_attributes == [hard]
    assert plan.soft_attributes == [soft]


def test_plan_invalid_hard_attribute():
    attribute = QueryAttribute(
        name="color",
        value="black",
        constraint="soft",
    )

    with pytest.raises(ValidationError):
        make_plan(hard_attributes=[attribute])


def test_plan_invalid_soft_attribute():
    attribute = QueryAttribute(
        name="connectivity",
        value="wireless",
        constraint="hard",
    )

    with pytest.raises(ValidationError):
        make_plan(soft_attributes=[attribute])


def test_plan_invalid_strategy():
    with pytest.raises(ValidationError):
        make_plan(strategy="invalid")


def test_plan_empty_query():
    with pytest.raises(ValidationError):
        make_plan(search_query=" ")


def test_plan_independent_defaults():
    first = make_plan()
    second = make_plan()

    first.alternatives.append(make_candidate())

    assert second.alternatives == []


def test_plan_rejects_extra_fields():
    with pytest.raises(ValidationError):
        make_plan(raw_dsl={"match_all": {}})