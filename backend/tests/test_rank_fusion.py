import pytest

from backend.app.search.rank_fusion import (
    ReciprocalRankFusion,
)


def test_basic_fusion():

    fusion = ReciprocalRankFusion()

    results = fusion.fuse([
        ["A", "B", "C", "D", "E"],
        ["B", "C", "F", "A", "G"],
    ])

    assert results[0][0] == "B"
    assert results[1][0] == "A"
    assert results[2][0] == "C"


def test_score_calculation():

    fusion = ReciprocalRankFusion(k=60)

    results = dict(fusion.fuse([
        ["A", "B"],
        ["B", "A"],
    ]))

    expected = 1 / 61 + 1 / 62

    assert results["A"] == pytest.approx(expected)
    assert results["B"] == pytest.approx(expected)


def test_single_ranking():

    fusion = ReciprocalRankFusion()

    results = fusion.fuse([
        ["C", "B", "A"]
    ])

    assert [item[0] for item in results] == [
        "C", "B", "A"
    ]


def test_disjoint_rankings():

    fusion = ReciprocalRankFusion()

    results = fusion.fuse([
        ["A", "B"],
        ["C", "D"],
    ])

    assert len(results) == 4


def test_duplicate_products():

    fusion = ReciprocalRankFusion()

    results = dict(fusion.fuse([
        ["A", "A", "B"]
    ]))

    assert results["A"] == pytest.approx(1 / 61)


def test_empty_rankings():

    fusion = ReciprocalRankFusion()

    assert fusion.fuse([]) == []
    assert fusion.fuse([[], []]) == []


def test_deterministic_tie_breaking():

    fusion = ReciprocalRankFusion()

    results = fusion.fuse([
        ["B"],
        ["A"],
    ])

    assert results[0][0] == "A"
    assert results[1][0] == "B"


def test_custom_k():

    fusion = ReciprocalRankFusion(k=10)

    results = dict(fusion.fuse([
        ["A"]
    ]))

    assert results["A"] == pytest.approx(1 / 11)


def test_invalid_k():

    with pytest.raises(ValueError):
        ReciprocalRankFusion(k=-1)


def test_missing_product_contribution():

    fusion = ReciprocalRankFusion()

    results = dict(fusion.fuse([
        ["A", "B"],
        ["C"],
    ]))

    assert results["A"] == pytest.approx(1 / 61)
    assert results["B"] == pytest.approx(1 / 62)
    assert results["C"] == pytest.approx(1 / 61)