from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest

from backend.app.llm.circuit_breaker import (
    CircuitBreaker,
    CircuitState,
)

from backend.app.llm.exceptions import (
    LLMCircuitOpenError,
    LLMConnectionError,
    LLMTimeoutError,
    LLMResponseError,
)


class FakeClock:

    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def successful_operation():
    return "success"


def timeout_operation():
    raise LLMTimeoutError("Provider timed out")


def connection_failure():
    raise LLMConnectionError("Provider unavailable")


def invalid_response():
    raise LLMResponseError("Invalid response")


def open_circuit(breaker):
    for _ in range(breaker.failure_threshold):
        with pytest.raises(LLMTimeoutError):
            breaker.call(timeout_operation)


def test_successful_request():

    breaker = CircuitBreaker()

    assert breaker.call(successful_operation) == "success"
    assert breaker.state == CircuitState.CLOSED


def test_circuit_opens_after_failure_threshold():

    breaker = CircuitBreaker(failure_threshold=3)

    open_circuit(breaker)

    assert breaker.state == CircuitState.OPEN


def test_open_circuit_rejects_provider_call():

    breaker = CircuitBreaker(failure_threshold=1)

    open_circuit(breaker)

    def should_not_execute():
        pytest.fail("Provider should not be called")

    with pytest.raises(LLMCircuitOpenError):
        breaker.call(should_not_execute)


def test_success_resets_failure_count():

    breaker = CircuitBreaker(failure_threshold=2)

    with pytest.raises(LLMTimeoutError):
        breaker.call(timeout_operation)

    breaker.call(successful_operation)

    with pytest.raises(LLMTimeoutError):
        breaker.call(timeout_operation)

    assert breaker.state == CircuitState.CLOSED


def test_connection_errors_count_as_failures():

    breaker = CircuitBreaker(failure_threshold=1)

    with pytest.raises(LLMConnectionError):
        breaker.call(connection_failure)

    assert breaker.state == CircuitState.OPEN


def test_invalid_response_does_not_open_circuit():

    breaker = CircuitBreaker(failure_threshold=1)

    with pytest.raises(LLMResponseError):
        breaker.call(invalid_response)

    assert breaker.state == CircuitState.CLOSED


def test_circuit_recovers_after_successful_probe():

    clock = FakeClock()

    breaker = CircuitBreaker(
        failure_threshold=1,
        recovery_timeout=30,
        clock=clock,
    )

    open_circuit(breaker)

    clock.advance(30)

    def recovery_operation():
        assert breaker.state == CircuitState.HALF_OPEN
        return "recovered"

    assert breaker.call(recovery_operation) == "recovered"
    assert breaker.state == CircuitState.CLOSED


def test_failed_recovery_reopens_circuit():

    clock = FakeClock()

    breaker = CircuitBreaker(
        failure_threshold=1,
        recovery_timeout=30,
        clock=clock,
    )

    open_circuit(breaker)

    clock.advance(30)

    with pytest.raises(LLMTimeoutError):
        breaker.call(timeout_operation)

    assert breaker.state == CircuitState.OPEN

    with pytest.raises(LLMCircuitOpenError):
        breaker.call(successful_operation)


def test_only_one_half_open_request_allowed():

    clock = FakeClock()

    breaker = CircuitBreaker(
        failure_threshold=1,
        recovery_timeout=30,
        clock=clock,
    )

    open_circuit(breaker)
    clock.advance(30)

    started = Event()
    release = Event()

    def recovery_operation():
        started.set()

        if not release.wait(timeout=5):
            raise RuntimeError("Test synchronization failed")

        return "recovered"

    with ThreadPoolExecutor(max_workers=2) as executor:

        future = executor.submit(
            breaker.call,
            recovery_operation,
        )

        try:
            assert started.wait(timeout=5)

            assert breaker.state == CircuitState.HALF_OPEN

            with pytest.raises(LLMCircuitOpenError):
                breaker.call(successful_operation)

        finally:
            release.set()

        assert future.result(timeout=5) == "recovered"

    assert breaker.state == CircuitState.CLOSED


def test_stale_success_cannot_close_open_circuit():

    breaker = CircuitBreaker(failure_threshold=1)

    started = Event()
    release = Event()

    def slow_operation():
        started.set()

        if not release.wait(timeout=5):
            raise RuntimeError("Test synchronization failed")

        return "success"

    with ThreadPoolExecutor(max_workers=2) as executor:

        future = executor.submit(
            breaker.call,
            slow_operation,
        )

        try:
            assert started.wait(timeout=5)

            with pytest.raises(LLMTimeoutError):
                breaker.call(timeout_operation)

            assert breaker.state == CircuitState.OPEN

        finally:
            release.set()

        assert future.result(timeout=5) == "success"

    assert breaker.state == CircuitState.OPEN