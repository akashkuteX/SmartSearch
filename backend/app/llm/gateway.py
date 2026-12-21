from time import perf_counter
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from backend.app.llm.provider import LLMProvider
from backend.app.llm.circuit_breaker import CircuitBreaker
from backend.app.llm.bulkhead import LLMBulkhead

from backend.app.llm.exceptions import (
    LLMError,
    LLMTimeoutError,
    LLMConnectionError,
    LLMResponseError,
    LLMCircuitOpenError,
    LLMBusyError,
)

from backend.app.core.metrics import get_http_metrics


T = TypeVar("T", bound=BaseModel)


class LLMGateway:

    def __init__(
        self,
        provider: LLMProvider,
        circuit_breaker: CircuitBreaker | None = None,
        bulkhead: LLMBulkhead | None = None,
    ):
        self.provider = provider
        self.circuit_breaker = circuit_breaker
        self.bulkhead = bulkhead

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
            schema = response_model.model_json_schema()

            def generate() -> str:
                return self.provider.generate(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    schema=schema,
                )

            def protected_generate() -> str:

                if self.circuit_breaker is not None:
                    return self.circuit_breaker.call(
                        generate
                    )

                return generate()

            # Acquire capacity before calling the
            # provider or changing circuit state.
            if self.bulkhead is not None:

                with self.bulkhead.slot():
                    raw = protected_generate()

            else:
                raw = protected_generate()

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

        except LLMBusyError:
            outcome = "busy"
            raise

        except LLMCircuitOpenError:
            outcome = "circuit_open"
            raise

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