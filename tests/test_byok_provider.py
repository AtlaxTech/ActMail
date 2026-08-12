"""DeepSeek BYOK transport behavior and safe failure messages."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

import app.model.byok as byok_module
from app.model.byok import ByokAIProvider, LiveAIUnavailable


class _CompletionEndpoint:
    def __init__(self) -> None:
        self.request: dict | None = None

    def create(self, **kwargs):
        self.request = kwargs
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content='{"status":"ok"}'))],
            usage=SimpleNamespace(prompt_tokens=5, completion_tokens=3),
        )


def _config() -> dict[str, str]:
    return {
        "provider": "deepseek",
        "base_url": "https://api.deepseek.com",
        "model": "deepseek-v4-flash",
        "api_key": "sk-private-test-value",
    }


def test_deepseek_v4_json_calls_disable_default_thinking(monkeypatch):
    endpoint = _CompletionEndpoint()
    client = SimpleNamespace(chat=SimpleNamespace(completions=endpoint))
    monkeypatch.setattr(byok_module, "_client", lambda _config: client)

    result = ByokAIProvider().test_connection(_config())

    assert result["status"] == "connected"
    assert endpoint.request is not None
    assert endpoint.request["extra_body"] == {"thinking": {"type": "disabled"}}
    assert endpoint.request["max_tokens"] == 128


def test_provider_auth_failure_is_actionable_and_never_leaks_response(monkeypatch):
    class AuthenticationFailure(Exception):
        status_code = 401
        body = {"error": {"message": "rejected sk-private-test-value"}}

    monkeypatch.setattr(
        byok_module,
        "_client",
        lambda _config: (_ for _ in ()).throw(AuthenticationFailure()),
    )

    with pytest.raises(LiveAIUnavailable) as captured:
        ByokAIProvider().test_connection(_config())

    assert "rejected this API key" in str(captured.value)
    assert "sk-private-test-value" not in str(captured.value)
