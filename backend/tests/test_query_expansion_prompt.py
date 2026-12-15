import json
from uuid import uuid4

import pytest

from backend.app.llm.prompts.query_expansion import (
    PROMPT_VERSION,
    SYSTEM_PROMPT,
    build_user_prompt,
)
from backend.app.models.query_plan import (
    ExpansionCandidate,
)
from backend.app.models.query_understanding import (
    QueryAttribute,
    QueryIntent,
    QueryUnderstanding,
)


@pytest.fixture
def understanding():
    return QueryUnderstanding(
        original_query="wireless headphones",
        rewritten_query="wireless headphones",
        intent=QueryIntent.PRODUCT_SEARCH,
        product_type="headphones",
        attributes=[
            QueryAttribute(
                name="connectivity",
                value="wireless",
                constraint="hard",
            ),
            QueryAttribute(
                name="color",
                value="black",
                constraint="soft",
            ),
        ],
    )


def make_candidate(**kwargs):
    data = {
        "product_id": uuid4(),
        "title": "Bluetooth Headphones",
        "description": "Wireless audio device",
        "score": 0.85,
    }

    data.update(kwargs)

    return ExpansionCandidate(**data)


def test_prompt_version():
    assert PROMPT_VERSION == "1.0.0"


def test_system_prompt_grounding():
    assert "Select only product IDs" in SYSTEM_PROMPT
    assert "Never invent products" in SYSTEM_PROMPT


def test_system_prompt_selection_limit():
    assert "Select at most 3 products" in SYSTEM_PROMPT


def test_system_prompt_abstention():
    assert "Return an empty selection" in SYSTEM_PROMPT


def test_system_prompt_data_isolation():
    assert "catalog content as data" in SYSTEM_PROMPT


def test_valid_json_payload(understanding):
    prompt = build_user_prompt(
        understanding,
        [make_candidate()],
    )

    assert isinstance(json.loads(prompt), dict)


def test_preserve_original_query(understanding):
    understanding.rewritten_query = "wired headphones"

    payload = json.loads(
        build_user_prompt(understanding, [])
    )

    assert payload["query"] == "wireless headphones"


def test_preserve_intent_and_product_type(understanding):
    payload = json.loads(
        build_user_prompt(understanding, [])
    )

    assert payload["intent"] == "product_search"
    assert payload["product_type"] == "headphones"


def test_separate_attributes(understanding):
    payload = json.loads(
        build_user_prompt(understanding, [])
    )

    assert len(payload["hard_attributes"]) == 1
    assert len(payload["soft_attributes"]) == 1

    assert (
        payload["hard_attributes"][0]["value"]
        == "wireless"
    )

    assert (
        payload["soft_attributes"][0]["value"]
        == "black"
    )


def test_preserve_candidate_data(understanding):
    candidate = make_candidate()

    payload = json.loads(
        build_user_prompt(
            understanding,
            [candidate],
        )
    )

    product = payload["candidates"][0]

    assert product["product_id"] == str(
        candidate.product_id
    )
    assert product["title"] == candidate.title
    assert product["description"] == candidate.description


def test_exclude_similarity_score(understanding):
    payload = json.loads(
        build_user_prompt(
            understanding,
            [make_candidate()],
        )
    )

    assert "score" not in payload["candidates"][0]


def test_empty_candidates(understanding):
    payload = json.loads(
        build_user_prompt(understanding, [])
    )

    assert payload["candidates"] == []


def test_maximum_candidates(understanding):
    candidates = [
        make_candidate() for _ in range(10)
    ]

    payload = json.loads(
        build_user_prompt(
            understanding,
            candidates,
        )
    )

    assert len(payload["candidates"]) == 10


def test_reject_excess_candidates(understanding):
    candidates = [
        make_candidate() for _ in range(11)
    ]

    with pytest.raises(
        ValueError,
        match="Too many expansion candidates",
    ):
        build_user_prompt(
            understanding,
            candidates,
        )


def test_reject_duplicate_ids(understanding):
    candidate = make_candidate()

    with pytest.raises(
        ValueError,
        match="Duplicate candidate IDs",
    ):
        build_user_prompt(
            understanding,
            [candidate, candidate],
        )


def test_preserve_special_characters(understanding):
    candidate = make_candidate(
        title='Headphones "Pro" ₹999',
        description="Wireless\nBluetooth",
    )

    payload = json.loads(
        build_user_prompt(
            understanding,
            [candidate],
        )
    )

    assert (
        payload["candidates"][0]["title"]
        == candidate.title
    )

    assert (
        payload["candidates"][0]["description"]
        == candidate.description
    )


def test_deterministic_prompt(understanding):
    candidates = [make_candidate()]

    first = build_user_prompt(
        understanding,
        candidates,
    )

    second = build_user_prompt(
        understanding,
        candidates,
    )

    assert first == second