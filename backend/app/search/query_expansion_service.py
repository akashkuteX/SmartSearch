import logging

from backend.app.llm.exceptions import LLMError
from backend.app.llm.gateway import LLMGateway
from backend.app.llm.prompts.query_expansion import (
    SYSTEM_PROMPT,
    build_user_prompt,
)
from backend.app.models.query_plan import (
    ExpansionCandidate,
    ExpansionSelection,
)
from backend.app.models.query_understanding import (
    QueryIntent,
    QueryUnderstanding,
)

from backend.app.search.expansion_guardrails import (
    ExpansionGuardrails,
)


logger = logging.getLogger(__name__)


class QueryExpansionService:

    def __init__(self, gateway: LLMGateway):
        self.gateway = gateway
        self.guardrails = ExpansionGuardrails()

    def expand(
        self,
        understanding: QueryUnderstanding,
        candidates: list[ExpansionCandidate],
    ) -> list[ExpansionCandidate]:

        # Skip expansion when no candidates exist
        if not candidates:
            return []

        # Skip queries with unknown intent
        if understanding.intent == QueryIntent.UNKNOWN:
            return []

        user_prompt = build_user_prompt(
            understanding,
            candidates,
        )

        try:
            selection = self.gateway.generate_structured(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=user_prompt,
                response_model=ExpansionSelection,
            )

        except LLMError as exc:
            # Preserve baseline search on LLM failure
            logger.warning(
                "Query expansion failed: %s",
                type(exc).__name__,
            )
            return []

        # Map supplied IDs to actual catalog candidates
        candidate_map = {
            candidate.product_id: candidate
            for candidate in candidates
        }

        # Reject ungrounded selections
        if any(
            product_id not in candidate_map
            for product_id in selection.selected_product_ids
        ):
            logger.warning(
                "Query expansion returned unknown product IDs"
            )
            return []

        # Preserve LLM selection order
        selected = [
            candidate_map[product_id].model_copy(deep=True)
            for product_id in selection.selected_product_ids
        ]

        # Remove candidates with detected contradictions
        validated = self.guardrails.validate(
            understanding,
            selected,
        )

        # Record rejected candidate count
        rejected_count = len(selected) - len(validated)

        if rejected_count:
            logger.info(
                "Expansion guardrails rejected %d candidates",
                rejected_count,
            )

        return validated