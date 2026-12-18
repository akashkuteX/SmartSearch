import pytest

from backend.app.ranking.intent_ranker import (
    IntentRanker,
    RelevanceLevel,
)


@pytest.fixture
def ranker():
    return IntentRanker()


@pytest.mark.parametrize(
    "query,product_type,attribute",
    [
        ("wireless headphones", "headphones", "wireless"),
        ("wired headphones", "headphones", "wired"),
        ("gaming laptop", "laptop", "gaming"),
        ("power bank", "power_bank", None),
        ("usb cable", "usb_cable", None),
        ("smart watch", "smartwatch", None),
        ("smartwatch", "smartwatch", None),
        ("earbuds", "headphones", None),
        ("WIRELESS HEADPHONES", "headphones", "wireless"),
        ("something affordable", None, None),
        ("laptop and headphones", None, None),
        ("", None, None),
    ],
)
def test_understand(ranker, query, product_type, attribute):
    intent = ranker.understand(query)

    assert intent.product_type == product_type
    assert intent.required_attribute == attribute


@pytest.mark.parametrize(
    "query,title,category,expected",
    [
        (
            "wireless headphones",
            "Sony Wireless Headphones",
            "In-Ear",
            RelevanceLevel.EXACT_MATCH,
        ),
        (
            "wireless headphones",
            "Bluetooth Headphones",
            "On-Ear",
            RelevanceLevel.EXACT_MATCH,
        ),
        (
            "wireless headphones",
            "TWS Earbuds",
            "In-Ear",
            RelevanceLevel.EXACT_MATCH,
        ),
        (
            "wireless headphones",
            "Wired Headphones",
            "In-Ear",
            RelevanceLevel.ATTRIBUTE_CONFLICT,
        ),
        (
            "wireless headphones",
            "Sony Headphones",
            "Over-Ear",
            RelevanceLevel.ATTRIBUTE_UNKNOWN,
        ),
        (
            "wireless headphones",
            "Wireless Mouse",
            "Mice",
            RelevanceLevel.WRONG_TYPE,
        ),
        (
            "wireless headphones",
            "Wireless Headphone Replacement Pads",
            "Earpads",
            RelevanceLevel.WRONG_TYPE,
        ),
        (
            "wireless headphones",
            "Wireless and Wired Headphones",
            "Over-Ear",
            RelevanceLevel.ATTRIBUTE_UNKNOWN,
        ),
        (
            "gaming laptop",
            "Acer Predator Gaming Laptop",
            "TraditionalLaptops",
            RelevanceLevel.EXACT_MATCH,
        ),
        (
            "gaming laptop",
            "Lenovo IdeaPad Laptop",
            "TraditionalLaptops",
            RelevanceLevel.ATTRIBUTE_UNKNOWN,
        ),
        (
            "gaming laptop",
            "Gaming Laptop Mouse",
            "GamingMice",
            RelevanceLevel.WRONG_TYPE,
        ),
        (
            "power bank",
            "MI 20000mAh Power Bank",
            "PowerBanks",
            RelevanceLevel.EXACT_MATCH,
        ),
        (
            "power bank",
            "USB Cable for Power Bank",
            "USBCables",
            RelevanceLevel.WRONG_TYPE,
        ),
        (
            "usb cable",
            "USB Type-C Cable",
            "USBCables",
            RelevanceLevel.EXACT_MATCH,
        ),
        (
            "smart watch",
            "Noise Smart Watch",
            "SmartWatches",
            RelevanceLevel.EXACT_MATCH,
        ),
        (
            "gaming laptop",
            "Acer Laptop",
            None,
            RelevanceLevel.ATTRIBUTE_UNKNOWN,
        ),
        (
            "something affordable",
            "Any Product",
            "Mice",
            RelevanceLevel.EXACT_MATCH,
        ),
    ],
)
def test_relevance_score(
    ranker, query, title, category, expected
):
    intent = ranker.understand(query)

    assert ranker.score(intent, title, category) == expected


def test_relevance_order():
    assert (
        RelevanceLevel.EXACT_MATCH
        > RelevanceLevel.ATTRIBUTE_UNKNOWN
        > RelevanceLevel.ATTRIBUTE_CONFLICT
        > RelevanceLevel.WRONG_TYPE
    )