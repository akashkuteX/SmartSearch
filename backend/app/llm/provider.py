
from typing import Any, Protocol


# Common interface for LLM providers
class LLMProvider(Protocol):

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: dict[str, Any],
    ) -> str:
        ...
