import pytest

from backend.app.evaluation.metrics import (
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
    ndcg_at_k,
)


def test_precision():
    assert precision_at_k(
        ["a", "b", "c"],
        {"a", "c"},
        3,
    ) == pytest.approx(2 / 3)


def test_recall():
    assert recall_at_k(
        ["a", "b"],
        {"a", "b", "c", "d"},
        2,
    ) == pytest.approx(0.5)


def test_reciprocal_rank():
    assert reciprocal_rank(
        ["a", "b", "c"],
        {"c"},
    ) == pytest.approx(1 / 3)


def test_ndcg_perfect_ranking():
    judgments = {"a": 2, "b": 1, "c": 0}

    assert ndcg_at_k(
        ["a", "b", "c"],
        judgments,
        3,
    ) == pytest.approx(1.0)


def test_ndcg_rewards_better_order():
    judgments = {"a": 2, "b": 1, "c": 0}

    good = ndcg_at_k(
        ["a", "b", "c"],
        judgments,
        3,
    )

    bad = ndcg_at_k(
        ["c", "b", "a"],
        judgments,
        3,
    )

    assert good > bad


def test_ndcg_empty_judgments():
    assert ndcg_at_k(["a"], {}, 5) == 0.0


def test_ndcg_no_relevant_products():
    assert ndcg_at_k(
        ["a", "b"],
        {"a": 0, "b": 0},
        2,
    ) == 0.0


def test_ndcg_empty_ranking():
    assert ndcg_at_k(
        [],
        {"a": 2},
        5,
    ) == 0.0


def test_ndcg_invalid_k():
    assert ndcg_at_k(
        ["a"],
        {"a": 2},
        0,
    ) == 0.0


def test_ndcg_duplicate_results():
    assert ndcg_at_k(
        ["a", "a", "a"],
        {"a": 2},
        3,
    ) == pytest.approx(1.0)