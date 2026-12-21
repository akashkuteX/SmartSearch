import pytest

from backend.app.llm.bulkhead import LLMBulkhead
from backend.app.llm.exceptions import LLMBusyError


def test_bulkhead_allows_available_capacity():

    bulkhead = LLMBulkhead(max_concurrent=1)

    with bulkhead.slot():
        pass


def test_bulkhead_rejects_excess_requests():

    bulkhead = LLMBulkhead(max_concurrent=1)

    with bulkhead.slot():

        with pytest.raises(LLMBusyError):

            with bulkhead.slot():
                pass


def test_bulkhead_releases_capacity():

    bulkhead = LLMBulkhead(max_concurrent=1)

    with bulkhead.slot():
        pass

    with bulkhead.slot():
        pass


def test_bulkhead_releases_capacity_after_failure():

    bulkhead = LLMBulkhead(max_concurrent=1)

    with pytest.raises(RuntimeError):

        with bulkhead.slot():
            raise RuntimeError("Provider failed")

    with bulkhead.slot():
        pass


def test_bulkhead_allows_multiple_configured_slots():

    bulkhead = LLMBulkhead(max_concurrent=2)

    with bulkhead.slot():

        with bulkhead.slot():

            with pytest.raises(LLMBusyError):

                with bulkhead.slot():
                    pass


def test_invalid_concurrency_configuration():

    with pytest.raises(ValueError):
        LLMBulkhead(max_concurrent=0)