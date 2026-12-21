from concurrent.futures import ThreadPoolExecutor
from threading import Event

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.core.rate_limiter import RateLimiter
from backend.app.core.traffic_middleware import (
    TrafficControlMiddleware,
)


def test_rate_limit_returns_429():

    app = FastAPI()

    @app.get("/v1/test")
    def endpoint():
        return {"status": "ok"}

    app.add_middleware(
        TrafficControlMiddleware,
        rate_limiter=RateLimiter(
            rate=1,
            burst=1,
            clock=lambda: 0.0,
        ),
    )

    with TestClient(app) as client:

        assert client.get("/v1/test").status_code == 200

        response = client.get("/v1/test")

        assert response.status_code == 429
        assert "retry-after" in response.headers


def test_health_endpoint_bypasses_rate_limit():

    app = FastAPI()

    @app.get("/health")
    def health():
        return {"status": "healthy"}

    app.add_middleware(
        TrafficControlMiddleware,
        rate_limiter=RateLimiter(
            rate=1,
            burst=1,
            clock=lambda: 0.0,
        ),
    )

    with TestClient(app) as client:

        for _ in range(10):
            assert client.get("/health").status_code == 200


def test_overload_returns_503_and_recovers():

    app = FastAPI()

    started = Event()
    release = Event()

    @app.get("/v1/slow")
    def slow_endpoint():

        started.set()

        if not release.wait(timeout=5):
            raise RuntimeError("Test synchronization failed")

        return {"status": "ok"}

    @app.get("/v1/fast")
    def fast_endpoint():
        return {"status": "ok"}

    @app.get("/ready")
    def ready():
        return {"status": "ready"}

    app.add_middleware(
        TrafficControlMiddleware,
        max_concurrent_requests=1,
    )

    with TestClient(app) as client:

        with ThreadPoolExecutor(max_workers=2) as executor:

            future = executor.submit(
                client.get,
                "/v1/slow",
            )

            try:
                assert started.wait(timeout=5)

                response = client.get("/v1/fast")

                assert response.status_code == 503
                assert "retry-after" in response.headers

                assert client.get("/ready").status_code == 200

            finally:
                release.set()

            assert future.result(timeout=5).status_code == 200

        assert client.get("/v1/fast").status_code == 200