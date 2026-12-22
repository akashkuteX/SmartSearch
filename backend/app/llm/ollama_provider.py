
import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from backend.app.llm.exceptions import (
    LLMConnectionError,
    LLMTimeoutError,
    LLMResponseError,
)


class OllamaProvider:

    def __init__(
        self,
        host: str,
        model: str,
        timeout: float = 30.0,
        keep_alive:str = "15m",
    ):
        self.host = host.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.keep_alive = keep_alive

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: dict[str, Any],
    ) -> str:

        # Build structured generation payload
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt,
                },
                {
                    "role": "user",
                    "content": user_prompt,
                },
            ],
            "format": schema,
            "stream": False,
            "think": False,
            "keep_alive": self.keep_alive,
            "options": {
                "temperature": 0,
                "num_predict": 512,
                "num_ctx": 4096,
            },
        }

        # Build HTTP request
        request = Request(
            url=f"{self.host}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        # Execute provider request
        try:
            with urlopen(
                request,
                timeout=self.timeout,
            ) as response:
                raw = response.read()

        except TimeoutError as exc:
            raise LLMTimeoutError(
                "Ollama request timed out"
            ) from exc

        except HTTPError as exc:
            raise LLMConnectionError(
                f"Ollama returned HTTP {exc.code}"
            ) from exc

        except URLError as exc:
            if isinstance(exc.reason, TimeoutError):
                raise LLMTimeoutError(
                    "Ollama request timed out"
                ) from exc

            raise LLMConnectionError(
                "Unable to connect to Ollama"
            ) from exc

        except OSError as exc:
            raise LLMConnectionError(
                "Ollama communication failed"
            ) from exc

        # Extract generated content
        try:
            result = json.loads(raw)

            if result.get("done_reason") == "length":
                raise LLMResponseError(
                    "Ollama response was truncated"
                )

            content = result["message"]["content"]

        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise LLMResponseError(
                "Invalid Ollama response"
            ) from exc

        # Reject empty responses
        if not isinstance(content, str) or not content.strip():
            raise LLMResponseError(
                "Ollama returned empty content"
            )

        return content
