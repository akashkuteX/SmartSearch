
from backend.app.llm.gateway import LLMGateway
from backend.app.llm.prompts.query_understanding import (
    SYSTEM_PROMPT,
    build_user_prompt,
)
from backend.app.models.query_understanding import (
    QueryUnderstanding,
)


class QueryUnderstandingService:

    def __init__(self, gateway: LLMGateway):
        self.gateway = gateway

    def understand(
        self,
        query: str,
        categories: list[str] | None = None,
    ) -> QueryUnderstanding:

        # Validate input query
        query = query.strip()

        if not query:
            raise ValueError("Query cannot be empty")

        if len(query) > 300:
            raise ValueError("Query exceeds maximum length")

        # Build structured user prompt
        user_prompt = build_user_prompt(
            query=query,
            categories=categories,
        )

        # Generate structured interpretation
        return self.gateway.generate_structured(
            system_prompt=SYSTEM_PROMPT,
            user_prompt=user_prompt,
            response_model=QueryUnderstanding,
        )
