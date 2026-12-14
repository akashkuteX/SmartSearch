
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from backend.app.llm.provider import LLMProvider
from backend.app.llm.exceptions import LLMResponseError


T = TypeVar("T", bound=BaseModel)


class LLMGateway:

    def __init__(self, provider: LLMProvider):
        self.provider = provider

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
    ) -> T:

        # Generate schema from response model
        schema = response_model.model_json_schema()

        # Generate structured response
        raw = self.provider.generate(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            schema=schema,
        )

        # Validate generated response
        try:
            return response_model.model_validate_json(raw)

        except ValidationError as exc:
            raise LLMResponseError(
                "LLM response failed schema validation"
            ) from exc
