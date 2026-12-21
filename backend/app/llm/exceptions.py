
# Base LLM exception
class LLMError(RuntimeError):
    pass


# Provider communication failure
class LLMConnectionError(LLMError):
    pass


# Provider timeout
class LLMTimeoutError(LLMError):
    pass


# Invalid generated response
class LLMResponseError(LLMError):
    pass


# LLM requests temporarily rejected by the circuit breaker
class LLMCircuitOpenError(LLMError):
    pass

# LLM concurrency capacity exhausted
class LLMBusyError(LLMError):
    pass
