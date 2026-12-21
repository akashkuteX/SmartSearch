from functools import wraps
from inspect import signature
from time import perf_counter

from backend.app.core.metrics import get_http_metrics
from backend.app.models.cache import CacheTier


SEARCH_MODES = {
    "keyword",
    "semantic",
    "hybrid",
}

RECOMMENDATION_STRATEGIES = {
    "trending",
    "popular",
    "similar",
    "personalized",
}


def observe_search(function):

    function_signature = signature(function)

    @wraps(function)
    def wrapper(*args, **kwargs):

        metrics = get_http_metrics()

        if metrics is None:
            return function(*args, **kwargs)

        arguments = function_signature.bind_partial(
            *args,
            **kwargs,
        )

        mode = arguments.arguments.get(
            "mode",
            "keyword",
        )

        if mode not in SEARCH_MODES:
            mode = "unknown"

        metrics.search_requests_total.labels(
            mode=mode,
        ).inc()

        started_at = perf_counter()

        try:

            result = function(*args, **kwargs)

            if getattr(result, "degraded", False) is True:

                metrics.search_degraded_total.labels(
                    mode=mode,
                ).inc()

            return result

        finally:

            metrics.search_duration.labels(
                mode=mode,
            ).observe(
                perf_counter() - started_at
            )

    return wrapper


def observe_recommendation(strategy):

    if strategy not in RECOMMENDATION_STRATEGIES:
        raise ValueError("Invalid recommendation strategy")

    def decorator(function):

        @wraps(function)
        def wrapper(*args, **kwargs):

            metrics = get_http_metrics()

            if metrics is None:
                return function(*args, **kwargs)

            metrics.recommendation_requests_total.labels(
                strategy=strategy,
            ).inc()

            started_at = perf_counter()

            try:

                result = function(*args, **kwargs)

                served_strategy = getattr(
                    result,
                    "strategy",
                    "unknown",
                )

                served_strategy = getattr(
                    served_strategy,
                    "value",
                    served_strategy,
                )

                if (
                    served_strategy
                    not in RECOMMENDATION_STRATEGIES
                ):
                    served_strategy = "unknown"

                metrics.recommendation_results_total.labels(
                    requested_strategy=strategy,
                    served_strategy=served_strategy,
                ).inc()

                if getattr(
                    result,
                    "degraded",
                    False,
                ) is True:

                    metrics.recommendation_degraded_total.labels(
                        strategy=strategy,
                    ).inc()

                return result

            finally:

                metrics.recommendation_duration.labels(
                    strategy=strategy,
                ).observe(
                    perf_counter() - started_at
                )

        return wrapper

    return decorator


def record_cache_lookup(
    tier: CacheTier | None = None,
    *,
    failed: bool = False,
) -> None:

    metrics = get_http_metrics()

    if metrics is None:
        return

    if failed:

        tier_name = "none"
        outcome = "error"

    elif tier in {
        CacheTier.L1,
        CacheTier.L2,
        CacheTier.SEMANTIC,
    }:

        tier_name = tier.name.lower()
        outcome = "hit"

    else:

        tier_name = "none"
        outcome = "miss"

    metrics.cache_lookups_total.labels(
        tier=tier_name,
        outcome=outcome,
    ).inc()