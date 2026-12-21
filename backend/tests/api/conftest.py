import pytest


@pytest.fixture(autouse=True)
def reset_rate_limiter():

    from backend.app.main import rate_limiter

    # Prevent rate-limit state leaking between tests.
    if rate_limiter is not None:
        rate_limiter.reset()

    try:
        yield

    finally:
        if rate_limiter is not None:
            rate_limiter.reset()