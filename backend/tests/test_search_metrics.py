import pytest

from backend.app.evaluation.metrics import (
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
    mean_reciprocal_rank,
)


def test_precision():
    retrieved = ["A", "B", "C", "D", "E"]
    relevant = {"A", "B", "D"}

    assert precision_at_k(
        retrieved, relevant, 5
    ) == pytest.approx(0.6)


def test_recall():
    retrieved = ["A", "B", "C", "D", "E"]
    relevant = {"A", "B", "D", "F", "G"}

    assert recall_at_k(
        retrieved, relevant, 5
    ) == pytest.approx(0.6)


def test_reciprocal_rank():
    retrieved = ["A", "B", "C"]
    relevant = {"C"}

    assert reciprocal_rank(
        retrieved, relevant
    ) == pytest.approx(1 / 3)


def test_mrr():
    rankings = [
        (["A", "B"], {"A"}),
        (["A", "B"], {"B"}),
    ]

    assert mean_reciprocal_rank(
        rankings
    ) == pytest.approx(0.75)


def test_no_relevant_results():
    retrieved = ["A", "B"]
    relevant = {"C"}

    assert precision_at_k(retrieved, relevant, 2) == 0
    assert recall_at_k(retrieved, relevant, 2) == 0
    assert reciprocal_rank(retrieved, relevant) == 0


def test_empty_results():
    assert precision_at_k([], {"A"}, 5) == 0
    assert recall_at_k([], {"A"}, 5) == 0
    assert reciprocal_rank([], {"A"}) == 0
    assert mean_reciprocal_rank([]) == 0