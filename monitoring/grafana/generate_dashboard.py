import json
from pathlib import Path


DATASOURCE = {
    "type": "prometheus",
    "uid": "smartsearch-prometheus",
}

PANELS = []

RATE_INTERVAL = "$__rate_interval"

HTTP_REQUESTS = "smartsearch_http_requests_total"
HTTP_DURATION = "smartsearch_http_request_duration_seconds"


def add_panel(
    title,
    panel_type,
    x,
    y,
    width,
    height,
    queries,
    unit="short",
    description="",
):
    targets = []

    for index, (expression, legend) in enumerate(queries):
        targets.append({
            "refId": chr(65 + index),
            "datasource": DATASOURCE,
            "expr": expression,
            "legendFormat": legend,
            "instant": panel_type == "stat",
            "range": panel_type != "stat",
        })

    panel = {
        "id": len(PANELS) + 1,
        "title": title,
        "description": description,
        "type": panel_type,
        "datasource": DATASOURCE,
        "gridPos": {
            "x": x,
            "y": y,
            "w": width,
            "h": height,
        },
        "targets": targets,
        "fieldConfig": {
            "defaults": {
                "unit": unit,
            },
            "overrides": [],
        },
    }

    if panel_type == "stat":
        panel["options"] = {
            "reduceOptions": {
                "calcs": ["lastNotNull"],
                "fields": "",
                "values": False,
            },
            "colorMode": "value",
            "graphMode": "none",
            "textMode": "auto",
        }

    else:
        panel["options"] = {
            "legend": {
                "displayMode": "list",
                "placement": "bottom",
                "showLegend": True,
            },
            "tooltip": {
                "mode": "multi",
                "sort": "desc",
            },
        }

    PANELS.append(panel)


def rate(metric, filters=""):
    selector = 'job="smartsearch-api"'

    if filters:
        selector += f",{filters}"

    return (
        f"rate({metric}{{{selector}}}"
        f"[{RATE_INTERVAL}])"
    )


def percentile(metric, quantile, group):
    expression = rate(f"{metric}_bucket")

    return (
        f"histogram_quantile({quantile}, "
        f"sum by (le, {group}) ({expression}))"
    )


def ratio(numerator, denominator):
    return (
        f"({numerator} or vector(0)) "
        f"/ ({denominator} > 0)"
    )


# -------------------------------------------------
# System overview
# -------------------------------------------------

traffic_filter = 'route!~"/health|/ready"'

request_rate = (
    f"sum({rate(HTTP_REQUESTS, traffic_filter)})"
)

error_rate = (
    f"sum({rate(HTTP_REQUESTS, traffic_filter + ',status_code=~\"5..\"')})"
)

add_panel(
    "API availability",
    "stat",
    0, 0, 6, 4,
    [('up{job="smartsearch-api"}', "API")],
    description="Prometheus scrape availability.",
)

PANELS[-1]["fieldConfig"]["defaults"].update({
    "mappings": [{
        "type": "value",
        "options": {
            "0": {"text": "DOWN", "color": "red"},
            "1": {"text": "UP", "color": "green"},
        },
    }],
    "thresholds": {
        "mode": "absolute",
        "steps": [
            {"color": "red", "value": None},
            {"color": "green", "value": 1},
        ],
    },
})


add_panel(
    "Requests per second",
    "stat",
    6, 0, 6, 4,
    [(request_rate, "Requests/sec")],
    "reqps",
)

add_panel(
    "Server error rate",
    "stat",
    12, 0, 6, 4,
    [(ratio(error_rate, request_rate), "5xx errors")],
    "percentunit",
)

add_panel(
    "Active requests",
    "stat",
    18, 0, 6, 4,
    [(
        'sum(smartsearch_http_requests_in_progress'
        '{job="smartsearch-api"})',
        "Requests",
    )],
)


# -------------------------------------------------
# HTTP performance
# -------------------------------------------------

add_panel(
    "HTTP P95 latency by route",
    "timeseries",
    0, 4, 12, 8,
    [(percentile(HTTP_DURATION, 0.95, "route"), "{{route}}")],
    "s",
)

add_panel(
    "HTTP throughput by route",
    "timeseries",
    12, 4, 12, 8,
    [(
        f"sum by (route) ({rate(HTTP_REQUESTS)})",
        "{{route}}",
    )],
    "reqps",
)


# -------------------------------------------------
# Search performance
# -------------------------------------------------

add_panel(
    "Search latency by mode",
    "timeseries",
    0, 12, 12, 8,
    [
        (
            percentile(
                "smartsearch_search_duration_seconds",
                0.50,
                "mode",
            ),
            "{{mode}} P50",
        ),
        (
            percentile(
                "smartsearch_search_duration_seconds",
                0.95,
                "mode",
            ),
            "{{mode}} P95",
        ),
    ],
    "s",
)

add_panel(
    "Search throughput and degradation",
    "timeseries",
    12, 12, 12, 8,
    [
        (
            f"sum by (mode) ({rate('smartsearch_search_requests_total')})",
            "{{mode}} requests",
        ),
        (
            f"sum by (mode) ({rate('smartsearch_search_degraded_total')})",
            "{{mode}} degraded",
        ),
    ],
    "reqps",
)


# -------------------------------------------------
# Cache performance
# -------------------------------------------------

cache_hits = (
    f"sum({rate('smartsearch_cache_lookups_total', 'outcome=\"hit\"')})"
)

cache_lookups = (
    f"sum({rate('smartsearch_cache_lookups_total')})"
)

add_panel(
    "Enrichment cache hit ratio",
    "timeseries",
    0, 20, 12, 8,
    [(ratio(cache_hits, cache_lookups), "Hit ratio")],
    "percentunit",
)

add_panel(
    "Cache lookups by tier",
    "timeseries",
    12, 20, 12, 8,
    [(
        "sum by (tier, outcome) "
        f"({rate('smartsearch_cache_lookups_total')})",
        "{{tier}} - {{outcome}}",
    )],
    "ops",
)


# -------------------------------------------------
# Recommendations
# -------------------------------------------------

add_panel(
    "Recommendation P95 latency",
    "timeseries",
    0, 28, 12, 8,
    [(
        percentile(
            "smartsearch_recommendation_duration_seconds",
            0.95,
            "strategy",
        ),
        "{{strategy}}",
    )],
    "s",
)

add_panel(
    "Recommendation strategies",
    "timeseries",
    12, 28, 12, 8,
    [(
        "sum by (requested_strategy, served_strategy) "
        f"({rate('smartsearch_recommendation_results_total')})",
        "{{requested_strategy}} → {{served_strategy}}",
    )],
    "reqps",
)


# -------------------------------------------------
# LLM performance
# -------------------------------------------------

add_panel(
    "LLM P95 latency",
    "timeseries",
    0, 36, 12, 8,
    [(
        percentile(
            "smartsearch_llm_duration_seconds",
            0.95,
            "outcome",
        ),
        "{{outcome}}",
    )],
    "s",
)

add_panel(
    "LLM outcomes and fallbacks",
    "timeseries",
    12, 36, 12, 8,
    [
        (
            f"sum by (outcome) ({rate('smartsearch_llm_requests_total')})",
            "{{outcome}}",
        ),
        (
            f"sum by (operation) ({rate('smartsearch_llm_fallback_total')})",
            "Fallback: {{operation}}",
        ),
    ],
    "reqps",
)


# -------------------------------------------------
# Kafka event pipeline
# -------------------------------------------------

add_panel(
    "Kafka event submissions",
    "timeseries",
    0, 44, 12, 8,
    [(
        "sum by (producer, outcome) "
        f"({rate('smartsearch_kafka_submission_total')})",
        "{{producer}} - {{outcome}}",
    )],
    "ops",
)

add_panel(
    "Kafka event deliveries",
    "timeseries",
    12, 44, 12, 8,
    [(
        "sum by (producer, outcome) "
        f"({rate('smartsearch_kafka_delivery_total')})",
        "{{producer}} - {{outcome}}",
    )],
    "ops",
)


# -------------------------------------------------
# Generate dashboard
# -------------------------------------------------

dashboard = {
    "id": None,
    "uid": "smartsearch-overview",
    "title": "SmartSearch — System Overview",
    "description": "Search, recommendations, LLM and event monitoring.",
    "schemaVersion": 39,
    "version": 1,
    "editable": False,
    "timezone": "browser",
    "refresh": "15s",
    "tags": [
        "smartsearch",
        "observability",
    ],
    "time": {
        "from": "now-30m",
        "to": "now",
    },
    "panels": PANELS,
}

# -------------------------------------------------
# Kafka consumer performance
# -------------------------------------------------

add_panel(
    "Kafka consumer processing outcomes",
    "timeseries",
    0, 52, 12, 8,
    [(
        "sum by (worker, outcome) "
        "(rate(smartsearch_kafka_consumer_events_total"
        "[$__rate_interval]))",
        "{{worker}} - {{outcome}}",
    )],
    "ops",
)

add_panel(
    "Kafka consumer persistence retries",
    "timeseries",
    12, 52, 12, 8,
    [(
        "sum by (worker) "
        "(rate(smartsearch_kafka_consumer_retries_total"
        "[$__rate_interval]))",
        "{{worker}}",
    )],
    "ops",
)

add_panel(
    "Kafka consumer P95 processing latency",
    "timeseries",
    0, 60, 12, 8,
    [(
        "histogram_quantile(0.95, "
        "sum by (le, worker) "
        "(rate(smartsearch_kafka_consumer_duration_seconds_bucket"
        "[$__rate_interval])))",
        "{{worker}}",
    )],
    "s",
)

add_panel(
    "Kafka worker availability",
    "timeseries",
    12, 60, 12, 8,
    [(
        'up{job=~"smartsearch-.*-consumer"}',
        "{{job}}",
    )],
)


if __name__ == "__main__":
    output = (
        Path(__file__).resolve().parent
        / "dashboards"
        / "smartsearch.json"
    )

    output.parent.mkdir(parents=True, exist_ok=True)

    output.write_text(
        json.dumps(dashboard, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"Dashboard generated: {output}")
    print(f"Total panels: {len(PANELS)}")