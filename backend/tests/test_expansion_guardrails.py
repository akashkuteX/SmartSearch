from uuid import uuid4

import pytest

from backend.app.models.query_plan import ExpansionCandidate
from backend.app.models.query_understanding import (
    QueryAttribute,
    QueryIntent,
    QueryUnderstanding,
)
from backend.app.search.expansion_guardrails import (
    ExpansionGuardrails,
)


@pytest.fixture
def guardrails():
    return ExpansionGuardrails()


def make_understanding(query, attributes=None):
    return QueryUnderstanding(
        original_query=query,
        rewritten_query=query,
        intent=QueryIntent.PRODUCT_SEARCH,
        attributes=attributes or [],
    )


def make_candidate(title):
    return ExpansionCandidate(
        product_id=uuid4(),
        title=title,
    )


def connectivity(value, constraint="hard"):
    return QueryAttribute(
        name="connectivity",
        value=value,
        constraint=constraint,
    )


@pytest.mark.parametrize(
    "title, rejected",
    [
        ("HP Wired Headphones", True),
        ("Sony Wireless Headphones", False),
        ("Bluetooth Headphones", False),
        ("TWS Earbuds", False),
        ("Premium Headphones", False),
        ("Wired and Wireless Headphones", False),
        ("WIRELESS HEADPHONES", False),
    ],
)
def test_wireless_constraint(
    guardrails, title, rejected
):
    understanding = make_understanding(
        "wireless headphones",
        [connectivity("wireless")],
    )

    candidate = make_candidate(title)

    reasons = guardrails.rejection_reasons(
        understanding, candidate
    )

    assert ("connectivity_conflict" in reasons) == rejected


def test_wired_constraint(guardrails):
    understanding = make_understanding(
        "wired headphones",
        [connectivity("wired")],
    )

    candidate = make_candidate("Bluetooth Headphones")

    assert guardrails.rejection_reasons(
        understanding, candidate
    ) == ["connectivity_conflict"]


def test_soft_constraint(guardrails):
    understanding = make_understanding(
        "headphones preferably wireless",
        [connectivity("wireless", "soft")],
    )

    candidate = make_candidate("Wired Headphones")

    assert guardrails.validate(
        understanding, [candidate]
    ) == [candidate]


@pytest.mark.parametrize(
    "title, rejected",
    [
        ("Samsung Tab S6 Screen Protector", True),
        ("iPad Tempered Glass Protector", True),
        ("Xiaomi Mi Pad Screen Protector", True),
        ("iPhone Screen Protector", False),
        ("Google Pixel Screen Protector", False),
        ("Phone and Tablet Protection Kit", False),
    ],
)
def test_device_compatibility(
    guardrails, title, rejected
):
    understanding = make_understanding(
        "something to protect my phone from scratches"
    )

    reasons = guardrails.rejection_reasons(
        understanding, make_candidate(title)
    )

    assert ("device_conflict" in reasons) == rejected


@pytest.mark.parametrize(
    "title, rejected",
    [
        ("Acer LCD Monitor", True),
        ("HDMI to VGA Adapter", False),
        ("Laptop to Monitor Cable", False),
        ("USB C Monitor Dock", False),
    ],
)
def test_product_role(
    guardrails, title, rejected
):
    understanding = make_understanding(
        "device to connect my laptop to a monitor"
    )

    reasons = guardrails.rejection_reasons(
        understanding, make_candidate(title)
    )

    assert ("product_role_conflict" in reasons) == rejected


@pytest.mark.parametrize(
    "title, rejected",
    [
        ("20000 mAh Power Bank", False),
        ("USB Charging Cable", True),
        ("Power Bank Cable", True),
        ("Power Bank Charging Cable", True),
        ("Samsung Wall Charger", True),
        ("Samsung Travel Adapter", True),
        ("Power Bank Organizer Bag", True),
        ("Portable Battery with USB Cable", False),
    ],
)
def test_charging_without_socket(
    guardrails, title, rejected
):
    understanding = make_understanding(
        "charge my phone without a wall socket"
    )

    reasons = guardrails.rejection_reasons(
        understanding, make_candidate(title)
    )

    assert ("charging_conflict" in reasons) == rejected


def test_ambiguous_travel_query(guardrails):
    understanding = make_understanding(
        "something to charge my phone while travelling"
    )

    candidate = make_candidate("Samsung Travel Adapter")

    assert guardrails.validate(
        understanding, [candidate]
    ) == [candidate]


def test_preserve_selection_order(guardrails):
    understanding = make_understanding(
        "wireless headphones",
        [connectivity("wireless")],
    )

    candidates = [
        make_candidate("Sony Wireless Headphones"),
        make_candidate("HP Wired Headphones"),
        make_candidate("Zebronics Bluetooth Headphones"),
    ]

    assert guardrails.validate(
        understanding, candidates
    ) == [candidates[0], candidates[2]]


def test_empty_candidates(guardrails):
    understanding = make_understanding("headphones")

    assert guardrails.validate(understanding, []) == []


def test_all_candidates_rejected(guardrails):
    understanding = make_understanding(
        "wireless headphones",
        [connectivity("wireless")],
    )

    candidates = [
        make_candidate("HP Wired Headphones"),
        make_candidate("JBL Wired Headphones"),
    ]

    assert guardrails.validate(
        understanding, candidates
    ) == []


def test_unrelated_query_not_rejected(guardrails):
    understanding = make_understanding(
        "tablet screen protector"
    )

    candidate = make_candidate(
        "Samsung Tablet Screen Protector"
    )

    assert guardrails.validate(
        understanding, [candidate]
    ) == [candidate]


def test_word_boundary(guardrails):
    assert not guardrails.contains("wireless", "wired")
    assert not guardrails.contains("desktop", "top")
    assert guardrails.contains("USB-C", "usb c")