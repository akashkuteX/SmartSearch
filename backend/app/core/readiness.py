import json
import logging

from typing import Callable
from urllib.request import urlopen


logger = logging.getLogger(__name__)

HealthCheck = Callable[[], bool]


def check_opensearch(client) -> bool:

    if client is None:
        return False

    health = client.cluster.health()

    # Yellow is acceptable for our single-node cluster.
    return (
        health.get("status") in {"green", "yellow"}
        and not health.get("timed_out", False)
    )


def check_redis(client) -> bool:

    if client is None:
        return False

    return bool(client.ping())


def check_kafka(producer, timeout: float) -> bool:

    if producer is None:
        return False

    return producer.check_health(timeout=timeout)


def check_ollama(
    host: str,
    model: str,
    timeout: float,
) -> bool:

    # Inspect available models without starting inference.
    with urlopen(
        f"{host.rstrip('/')}/api/tags",
        timeout=timeout,
    ) as response:

        payload = json.load(response)

    models = payload.get("models", [])

    return any(
        item.get("name") == model
        or item.get("model") == model
        for item in models
    )


def evaluate_check(
    name: str,
    check: HealthCheck | None,
) -> str:

    if check is None:
        return "disabled"

    try:

        return (
            "healthy"
            if check()
            else "unavailable"
        )

    except Exception as exc:

        logger.warning(
            "Readiness probe failed: dependency=%s error=%s",
            name,
            type(exc).__name__,
        )

        return "unavailable"


def evaluate_readiness(
    critical: dict[str, HealthCheck],
    optional: dict[str, HealthCheck | None],
) -> tuple[int, dict]:

    dependencies = {}

    for name, check in critical.items():

        dependencies[name] = evaluate_check(
            name,
            check,
        )

    for name, check in optional.items():

        dependencies[name] = evaluate_check(
            name,
            check,
        )

    unavailable_critical = [
        name
        for name in critical
        if dependencies[name] != "healthy"
    ]

    degraded = any(
        dependencies[name] == "unavailable"
        for name in optional
    )

    ready = not unavailable_critical

    response = {
        "status": "ready" if ready else "not_ready",
        "degraded": degraded,
        "dependencies": dependencies,
    }

    if not ready:

        response["detail"] = (
            "Critical dependencies unavailable: "
            + ", ".join(unavailable_critical)
        )

    return 200 if ready else 503, response