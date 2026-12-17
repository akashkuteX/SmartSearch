from unittest.mock import Mock

import pytest

from backend.app.cache.cache_manager import CacheManager
from backend.app.models.cache import CacheTier
from backend.app.models.search import SearchRequest
from backend.app.models.query_understanding import QueryIntent


@pytest.fixture
def manager():
    return CacheManager(
        l1=Mock(),
        l2=Mock(),
        semantic=Mock(),
    )


@pytest.fixture
def request_data():
    return SearchRequest(
        query="wireless headphones"
    )


@pytest.fixture
def enrichment():
    understanding = Mock()
    understanding.intent = QueryIntent.PRODUCT_SEARCH

    execution_plan = Mock()

    return understanding, execution_plan


def prepare_store(manager, monkeypatch):
    entry = Mock()

    monkeypatch.setattr(
        "backend.app.cache.cache_manager.CachedEnrichment",
        Mock(return_value=entry),
    )

    manager.valid = Mock(return_value=True)

    manager.l1.set.return_value = True
    manager.l2.set.return_value = True
    manager.semantic.set.return_value = True

    return entry


def test_default_writes_all_tiers(
    manager,
    request_data,
    enrichment,
    monkeypatch,
):
    prepare_store(manager, monkeypatch)

    assert manager.store(
        request_data,
        *enrichment,
    )

    manager.l1.set.assert_called_once()
    manager.l2.set.assert_called_once()
    manager.semantic.set.assert_called_once()


def test_semantic_only_write(
    manager,
    request_data,
    enrichment,
    monkeypatch,
):
    prepare_store(manager, monkeypatch)

    assert manager.store(
        request_data,
        *enrichment,
        tiers={CacheTier.SEMANTIC},
    )

    manager.l1.set.assert_not_called()
    manager.l2.set.assert_not_called()
    manager.semantic.set.assert_called_once()


def test_l2_and_semantic_write(
    manager,
    request_data,
    enrichment,
    monkeypatch,
):
    prepare_store(manager, monkeypatch)

    assert manager.store(
        request_data,
        *enrichment,
        tiers={
            CacheTier.L2,
            CacheTier.SEMANTIC,
        },
    )

    manager.l1.set.assert_not_called()
    manager.l2.set.assert_called_once()
    manager.semantic.set.assert_called_once()


def test_l1_only_write(
    manager,
    request_data,
    enrichment,
    monkeypatch,
):
    prepare_store(manager, monkeypatch)

    assert manager.store(
        request_data,
        *enrichment,
        tiers={CacheTier.L1},
    )

    manager.l1.set.assert_called_once()
    manager.l2.set.assert_not_called()
    manager.semantic.set.assert_not_called()


def test_empty_tier_selection(
    manager,
    request_data,
    enrichment,
):
    assert not manager.store(
        request_data,
        *enrichment,
        tiers=set(),
    )

    manager.l1.set.assert_not_called()
    manager.l2.set.assert_not_called()
    manager.semantic.set.assert_not_called()


def test_selected_tier_failure(
    manager,
    request_data,
    enrichment,
    monkeypatch,
):
    prepare_store(manager, monkeypatch)

    manager.semantic.set.return_value = False

    assert not manager.store(
        request_data,
        *enrichment,
        tiers={CacheTier.SEMANTIC},
    )


def test_unavailable_selected_tier(
    manager,
    request_data,
    enrichment,
    monkeypatch,
):
    prepare_store(manager, monkeypatch)

    manager.semantic = None

    assert not manager.store(
        request_data,
        *enrichment,
        tiers={CacheTier.SEMANTIC},
    )


@pytest.mark.parametrize("promote", [True, False])
def test_l2_promotion(
    manager,
    request_data,
    monkeypatch,
    promote,
):
    entry = Mock()

    manager.l1.get.return_value = None
    manager.l2.get.return_value = entry

    manager.valid = Mock(
        side_effect=[False, True]
    )

    manager.rebind = Mock(return_value=entry)

    monkeypatch.setattr(
        "backend.app.cache.cache_manager.CacheLookupResult",
        Mock(),
    )

    manager.get(
        request_data,
        promote=promote,
    )

    assert manager.l1.set.called == promote


@pytest.mark.parametrize("promote", [True, False])
def test_semantic_promotion(
    manager,
    request_data,
    monkeypatch,
    promote,
):
    entry = Mock()

    manager.l1.get.return_value = None
    manager.l2.get.return_value = None

    manager.semantic.get.return_value.hit = True
    manager.semantic.get.return_value.entry = entry
    manager.semantic.get.return_value.similarity = 0.95

    manager.valid = Mock(
        side_effect=[False, False, True]
    )

    manager.rebind = Mock(return_value=entry)

    monkeypatch.setattr(
        "backend.app.cache.cache_manager.CacheLookupResult",
        Mock(),
    )

    manager.get(
        request_data,
        promote=promote,
    )

    assert manager.l1.set.called == promote
    assert manager.l2.set.called == promote