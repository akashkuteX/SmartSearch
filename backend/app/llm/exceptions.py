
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
