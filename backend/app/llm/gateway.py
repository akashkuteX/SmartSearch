from time import perf_counter
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from backend.app.llm.provider import LLMProvider

from backend.app.llm.exceptions import (
    LLMError,
    LLMTimeoutError,
    LLMConnectionError,
    LLMResponseError,
)

from backend.app.core.metrics import get_http_metrics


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

        metrics = get_http_metrics()

        started_at = perf_counter()

        outcome = "unexpected_error"

        try:

            # Generate schema from response model.
            schema = response_model.model_json_schema()

            # Generate structured response.
            raw = self.provider.generate(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                schema=schema,
            )

            # Validate generated response.
            try:

                result = response_model.model_validate_json(
                    raw
                )

            except ValidationError as exc:

                raise LLMResponseError(
                    "LLM response failed schema validation"
                ) from exc

            outcome = "success"

            return result

        except LLMTimeoutError:

            outcome = "timeout"

            raise

        except LLMConnectionError:

            outcome = "connection_error"

            raise

        except LLMResponseError:

            outcome = "response_error"

            raise

        except LLMError:

            outcome = "llm_error"

            raise

        finally:

            if metrics is not None:

                metrics.llm_requests_total.labels(
                    outcome=outcome,
                ).inc()

                metrics.llm_duration.labels(
                    outcome=outcome,
                ).observe(
                    perf_counter() - started_at
                )