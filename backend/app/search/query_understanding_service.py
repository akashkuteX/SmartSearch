import logging

from backend.app.llm.exceptions import LLMError
from backend.app.llm.gateway import LLMGateway

from backend.app.llm.prompts.query_understanding import (
    SYSTEM_PROMPT,
    build_user_prompt,
)

from backend.app.models.query_understanding import (
    QueryUnderstanding,
    QueryIntent,
)

from backend.app.search.query_guardrails import (
    QueryGuardrails,
)

from backend.app.core.metrics import get_http_metrics


logger = logging.getLogger(__name__)


class QueryUnderstandingService:

    def __init__(self, gateway: LLMGateway):
        self.gateway = gateway
        self.guardrails = QueryGuardrails()

    def fallback(
        self,
        query: str,
        categories: list[str] | None = None,
    ) -> QueryUnderstanding:

        # Build a conservative interpretation.
        interpretation = QueryUnderstanding(
            original_query=query,
            rewritten_query=query,
            intent=QueryIntent.UNKNOWN,
            product_type=None,
            attributes=[],
        )

        # Apply deterministic validation.
        result = self.guardrails.validate(
            query,
            interpretation.model_copy(
                update={
                    "intent": QueryIntent.PRODUCT_SEARCH
                }
            ),
            categories,
        )

        # Avoid claiming an unverified product intent.
        if result.intent == QueryIntent.PRODUCT_SEARCH:
            result.intent = QueryIntent.UNKNOWN

        return result

    def understand(
        self,
        query: str,
        categories: list[str] | None = None,
    ) -> QueryUnderstanding:

        # Validate user input.
        query = query.strip()

        if not query:
            raise ValueError("Query cannot be empty")

        if len(query) > 300:
            raise ValueError("Query exceeds maximum length")

        user_prompt = build_user_prompt(
            query=query,
            categories=categories,
        )

        try:

            # Generate structured interpretation.
            interpretation = self.gateway.generate_structured(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=user_prompt,
                response_model=QueryUnderstanding,
            )

        except LLMError as exc:

            metrics = get_http_metrics()

            if metrics is not None:

                metrics.llm_fallback_total.labels(
                    operation="query_understanding",
                ).inc()

            # Continue without LLM enrichment.
            logger.warning(
                "Query understanding fallback: %s",
                type(exc).__name__,
            )

            return self.fallback(query, categories)

        # Validate successful LLM responses.
        return self.guardrails.validate(
            query,
            interpretation,
            categories,
        )