
import json
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError

import pytest

from backend.app.llm.exceptions import (
    LLMConnectionError,
    LLMTimeoutError,
    LLMResponseError,
)
from backend.app.llm.gateway import LLMGateway
from backend.app.llm.ollama_provider import OllamaProvider
from backend.app.models.query_understanding import (
    QueryUnderstanding,
)


@pytest.fixture
def provider():
    return OllamaProvider(
        host="http://127.0.0.1:11434",
        model="qwen3:1.7b",
        timeout=30,
    )


@pytest.fixture
def valid_content():
    return json.dumps({
        "original_query": "wireless headphones",
        "rewritten_query": "wireless headphones",
        "intent": "product_search",
        "product_type": "headphones",
    })


# Mock successful HTTP response
def mock_response(payload):
    response = MagicMock()
    response.__enter__.return_value.read.return_value = (
        json.dumps(payload).encode("utf-8")
    )
    return response


# Validate provider initialization
def test_provider_initialization(provider):
    assert provider.model == "qwen3:1.7b"
    assert provider.timeout == 30


# Normalize provider host
def test_host_normalization():
    provider = OllamaProvider(
        host="http://127.0.0.1:11434/",
        model="qwen3:1.7b",
    )

    assert provider.host == "http://127.0.0.1:11434"


# Validate successful generation
@patch("backend.app.llm.ollama_provider.urlopen")
def test_successful_generation(mock_open, provider, valid_content):
    mock_open.return_value = mock_response({
        "message": {"content": valid_content},
        "done_reason": "stop",
    })

    result = provider.generate(
        "Extract product information",
        "wireless headphones",
        QueryUnderstanding.model_json_schema(),
    )

    assert result == valid_content


# Validate outgoing request configuration
@patch("backend.app.llm.ollama_provider.urlopen")
def test_request_payload(mock_open, provider, valid_content):
    mock_open.return_value = mock_response({
        "message": {"content": valid_content},
    })

    schema = QueryUnderstanding.model_json_schema()

    provider.generate("system", "user", schema)

    request = mock_open.call_args.args[0]
    payload = json.loads(request.data)

    assert request.full_url.endswith("/api/chat")
    assert request.get_method() == "POST"
    assert payload["model"] == provider.model
    assert payload["format"] == schema
    assert payload["stream"] is False
    assert payload["think"] is False
    assert payload["options"]["temperature"] == 0
    assert payload["messages"][0]["role"] == "system"
    assert payload["messages"][1]["role"] == "user"
    assert mock_open.call_args.kwargs["timeout"] == 30


# Handle direct socket timeout
@patch("backend.app.llm.ollama_provider.urlopen")
def test_timeout(mock_open, provider):
    mock_open.side_effect = TimeoutError("timed out")

    with pytest.raises(LLMTimeoutError):
        provider.generate("system", "user", {})


# Handle wrapped timeout
@patch("backend.app.llm.ollama_provider.urlopen")
def test_wrapped_timeout(mock_open, provider):
    mock_open.side_effect = URLError(
        TimeoutError("timed out")
    )

    with pytest.raises(LLMTimeoutError):
        provider.generate("system", "user", {})


# Handle unavailable Ollama server
@patch("backend.app.llm.ollama_provider.urlopen")
def test_connection_error(mock_open, provider):
    mock_open.side_effect = URLError("Connection refused")

    with pytest.raises(LLMConnectionError):
        provider.generate("system", "user", {})


# Handle HTTP errors
@patch("backend.app.llm.ollama_provider.urlopen")
def test_http_error(mock_open, provider):
    mock_open.side_effect = HTTPError(
        url=provider.host,
        code=500,
        msg="Internal Server Error",
        hdrs=None,
        fp=None,
    )

    with pytest.raises(LLMConnectionError):
        provider.generate("system", "user", {})


# Reject malformed provider responses
@patch("backend.app.llm.ollama_provider.urlopen")
def test_invalid_provider_response(mock_open, provider):
    mock_open.return_value = mock_response({
        "unexpected": "response",
    })

    with pytest.raises(LLMResponseError):
        provider.generate("system", "user", {})


# Reject empty generated content
@patch("backend.app.llm.ollama_provider.urlopen")
def test_empty_content(mock_open, provider):
    mock_open.return_value = mock_response({
        "message": {"content": "   "},
    })

    with pytest.raises(LLMResponseError):
        provider.generate("system", "user", {})


# Reject truncated generation
@patch("backend.app.llm.ollama_provider.urlopen")
def test_truncated_response(mock_open, provider):
    mock_open.return_value = mock_response({
        "message": {"content": "{}"},
        "done_reason": "length",
    })

    with pytest.raises(LLMResponseError):
        provider.generate("system", "user", {})


# Validate structured gateway response
def test_gateway_success(valid_content):
    provider = MagicMock()
    provider.generate.return_value = valid_content

    gateway = LLMGateway(provider)

    result = gateway.generate_structured(
        "system",
        "wireless headphones",
        QueryUnderstanding,
    )

    assert isinstance(result, QueryUnderstanding)
    assert result.product_type == "headphones"


# Verify schema forwarding
def test_gateway_schema_forwarding(valid_content):
    provider = MagicMock()
    provider.generate.return_value = valid_content

    gateway = LLMGateway(provider)

    gateway.generate_structured(
        "system",
        "user",
        QueryUnderstanding,
    )

    provider.generate.assert_called_once_with(
        system_prompt="system",
        user_prompt="user",
        schema=QueryUnderstanding.model_json_schema(),
    )


# Reject invalid generated JSON
def test_gateway_invalid_json():
    provider = MagicMock()
    provider.generate.return_value = "not valid JSON"

    gateway = LLMGateway(provider)

    with pytest.raises(LLMResponseError):
        gateway.generate_structured(
            "system", "user", QueryUnderstanding
        )


# Reject schema violations
def test_gateway_schema_violation():
    provider = MagicMock()
    provider.generate.return_value = json.dumps({
        "original_query": "headphones",
        "rewritten_query": "headphones",
        "intent": "invalid_intent",
    })

    gateway = LLMGateway(provider)

    with pytest.raises(LLMResponseError):
        gateway.generate_structured(
            "system", "user", QueryUnderstanding
        )


# Propagate provider failures
def test_gateway_provider_failure():
    provider = MagicMock()
    provider.generate.side_effect = LLMTimeoutError(
        "Request timed out"
    )

    gateway = LLMGateway(provider)

    with pytest.raises(LLMTimeoutError):
        gateway.generate_structured(
            "system", "user", QueryUnderstanding
        )
