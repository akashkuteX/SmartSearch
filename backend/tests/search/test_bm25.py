import pytest

from backend.app.search.bm25 import BM25


def test_relevant_document_ranks_first():
    engine = BM25([
        "Sony wireless headphones",
        "Samsung wireless mouse",
        "Apple charging cable",
    ])

    results = engine.search("Sony headphones")

    assert results[0][0] == 0


def test_rare_term_has_higher_idf():
    engine = BM25([
        "sony wireless headphones",
        "wireless mouse",
        "wireless keyboard",
    ])

    assert engine.idf("sony") > engine.idf("wireless")


def test_no_matching_documents():
    engine = BM25([
        "wireless headphones",
        "gaming mouse",
    ])

    assert engine.search("refrigerator") == []


def test_case_insensitive_search():
    engine = BM25(["Sony Headphones"])

    assert engine.search("SONY") == engine.search("sony")


def test_term_frequency_saturation():
    engine = BM25(
        ["sony", "sony sony sony sony sony"],
        b=0,
    )

    first = engine.score("sony", 0)
    second = engine.score("sony", 1)

    assert second > first
    assert second < first * 5


def test_document_length_normalization():
    engine = BM25([
        "sony headphones",
        "sony headphones with many additional words",
    ])

    assert engine.score("sony", 0) > engine.score("sony", 1)


def test_empty_corpus():
    engine = BM25([])

    assert engine.search("sony") == []


def test_bm25_formula():
    engine = BM25(["sony headphones"])

    assert engine.score("sony", 0) == pytest.approx(
        engine.idf("sony")
    )