import pytest

from backend.app.core.rate_limiter import RateLimiter


class FakeClock:

    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def test_requests_allowed_with_available_tokens():

    limiter = RateLimiter(rate=1, burst=2)

    assert limiter.allow("client-a") == (True, 0)
    assert limiter.allow("client-a") == (True, 0)


def test_requests_rejected_when_bucket_empty():

    limiter = RateLimiter(rate=1, burst=1)

    limiter.allow("client-a")

    allowed, retry_after = limiter.allow("client-a")

    assert allowed is False
    assert retry_after >= 1


def test_tokens_refill_over_time():

    clock = FakeClock()

    limiter = RateLimiter(
        rate=2,
        burst=1,
        clock=clock,
    )

    assert limiter.allow("client-a")[0]
    assert not limiter.allow("client-a")[0]

    clock.advance(0.5)

    assert limiter.allow("client-a")[0]


def test_bucket_never_exceeds_burst_capacity():

    clock = FakeClock()

    limiter = RateLimiter(
        rate=10,
        burst=2,
        clock=clock,
    )

    limiter.allow("client-a")

    clock.advance(100)

    assert limiter.allow("client-a")[0]
    assert limiter.allow("client-a")[0]
    assert not limiter.allow("client-a")[0]


def test_clients_have_independent_buckets():

    limiter = RateLimiter(rate=1, burst=1)

    assert limiter.allow("client-a")[0]
    assert not limiter.allow("client-a")[0]

    assert limiter.allow("client-b")[0]


def test_client_storage_is_bounded():

    limiter = RateLimiter(
        rate=1,
        burst=1,
        max_clients=1,
    )

    assert limiter.allow("client-a")[0]
    assert not limiter.allow("client-b")[0]


def test_idle_clients_are_removed():

    clock = FakeClock()

    limiter = RateLimiter(
        rate=1,
        burst=1,
        max_clients=1,
        clock=clock,
    )

    assert limiter.allow("client-a")[0]

    clock.advance(61)

    assert limiter.allow("client-b")[0]


@pytest.mark.parametrize(
    "rate,burst",
    [(0, 1), (-1, 1), (1, 0)],
)
def test_invalid_configuration(rate, burst):

    with pytest.raises(ValueError):
        RateLimiter(rate=rate, burst=burst)

def reset(self) -> None:
    """Clear all client rate-limiting state."""

    with self._lock:

        self._buckets.clear()

        self._next_cleanup = (
            self._clock() + self._idle_timeout
        )