import json
import random

from collections import Counter

from locust import (
    HttpUser,
    task,
    between,
    constant,
    events,
)


QUERIES = (
    "headphones",
    "wireless mouse",
    "smartwatch",
    "USB cable",
    "power bank",
    "bluetooth speaker",
    "phone charger",
)

AI_QUERIES = (
    "wireless headphones under 2000 rupees",
    "smartwatch for fitness tracking",
    "portable speaker with good battery life",
    "fast charging USB cable for Android",
    "comfortable headphones for office calls",
)

SEARCH_MODES = (
    "keyword",
    "semantic",
    "hybrid",
)


status_counts = Counter()


@events.test_start.add_listener
def reset_statistics(environment, **kwargs):

    status_counts.clear()


@events.test_stop.add_listener
def report_statistics(environment, **kwargs):

    print(
        "\nHTTP response status summary:\n",
        json.dumps(
            dict(status_counts),
            indent=2,
            sort_keys=True,
        ),
    )


def validate_response(
    response,
    allow_overload=False,
):

    status = response.status_code

    status_counts[str(status)] += 1

    if status == 200:

        try:
            payload = response.json()

            if not isinstance(
                payload.get("results"),
                list,
            ):
                response.failure(
                    "Missing or invalid product results"
                )
                return

        except (ValueError, AttributeError, TypeError):

            response.failure("Invalid response JSON")
            return

        response.success()
        return

    # Record intentional protection responses separately
    # from unexpected application failures.
    if allow_overload and status in (429, 503):

        expected_detail = {
            429: "Rate limit exceeded",
            503: "Service temporarily overloaded",
        }

        try:
            detail = response.json().get("detail")

        except (ValueError, AttributeError):
            detail = None

        if (
            detail == expected_detail[status]
            and response.headers.get("Retry-After")
        ):
            response.success()
            return

    response.failure(
        f"Unexpected HTTP status: {status}"
    )


class NormalTrafficUser(HttpUser):

    wait_time = between(1, 2)

    @task(7)
    def search_products(self):

        mode = random.choice(SEARCH_MODES)

        params = {
            "q": random.choice(QUERIES),
            "mode": mode,
            "enrich": "false",
            "page": 1,
            "page_size": 20,
            "currency": "INR",
        }

        with self.client.get(
            "/v1/search",
            params=params,
            name=f"/v1/search [{mode}]",
            catch_response=True,
            timeout=20,
        ) as response:

            validate_response(response)

    @task(3)
    def trending_products(self):

        with self.client.get(
            "/v1/recommendations/trending",
            params={
                "limit": 5,
                "currency": "INR",
            },
            name="/v1/recommendations/trending",
            catch_response=True,
            timeout=20,
        ) as response:

            validate_response(response)


class OverloadUser(HttpUser):

    # Deliberately exceed the configured rate limit.
    wait_time = constant(0.1)

    @task
    def overload_search(self):

        with self.client.get(
            "/v1/search",
            params={
                "q": random.choice(QUERIES),
                "mode": "keyword",
                "enrich": "false",
                "page_size": 10,
                "currency": "INR",
            },
            name="/v1/search [overload]",
            catch_response=True,
            timeout=20,
        ) as response:

            validate_response(
                response,
                allow_overload=True,
            )


class EnrichedSearchUser(HttpUser):

    wait_time = between(1, 2)

    @task
    def enriched_search(self):

        with self.client.get(
            "/v1/search",
            params={
                "q": random.choice(AI_QUERIES),
                "mode": "hybrid",
                "enrich": "true",
                "page_size": 10,
                "currency": "INR",
            },
            name="/v1/search [AI enrichment]",
            catch_response=True,
            timeout=25,
        ) as response:

            validate_response(response)