"""Live BYOK providers for DeepSeek and OpenAI-compatible endpoints.

Keys are supplied at call time from the local settings repository.  This
module never logs, serializes, or returns them.  Raw model proposals still
cross the existing Pydantic gateway before they can affect the workflow.
"""
from __future__ import annotations

import json
from typing import Any, Protocol

from app.domain.analysis import EmailAnalysis
from app.domain.email import Email
from app.domain.plan import AgentPlan
from app.model.base import ModelCallResult, ModelUsage, RepairContext
from app.model.fake import FakeModel
from app.model.prompts import build_analyze_messages, build_plan_messages


class SettingsReader(Protocol):
    def get_provider_settings(self, *, include_secret: bool) -> dict[str, Any] | None: ...


class ByokRequired(RuntimeError):
    pass


class LiveAIUnavailable(RuntimeError):
    pass


DEFAULT_DEEPSEEK_MODEL = "deepseek-v4-flash"


def _client(config: dict[str, Any]):
    import openai

    base_url = config.get("base_url") or "https://api.deepseek.com"
    if not base_url.startswith(("https://", "http://127.0.0.1", "http://localhost")):
        raise ValueError("BYOK base URL must use HTTPS")
    return openai.OpenAI(api_key=config["api_key"], base_url=base_url)


def _json_mode_options(config: dict[str, Any]) -> dict[str, Any]:
    """Keep structured mailbox calls out of DeepSeek V4's default thinking mode.

    DeepSeek V4 enables thinking by default. These product calls need a compact,
    schema-shaped JSON result, so reasoning tokens add latency and can consume a
    small connection-test budget before any final JSON is emitted. The option is
    intentionally limited to DeepSeek endpoints so compatible providers do not
    receive a vendor-specific field.
    """

    provider = str(config.get("provider") or "deepseek").lower()
    base_url = str(config.get("base_url") or "https://api.deepseek.com").lower()
    if provider == "deepseek" or "api.deepseek.com" in base_url:
        return {"extra_body": {"thinking": {"type": "disabled"}}}
    return {}


def _provider_error_message(exc: Exception) -> str:
    """Translate provider failures into useful messages without exposing secrets."""

    if isinstance(exc, json.JSONDecodeError):
        return "DeepSeek connected but returned invalid JSON. Try the request again."

    status_code = getattr(exc, "status_code", None)
    body = getattr(exc, "body", None)
    error_code = ""
    if isinstance(body, dict):
        error = body.get("error", body)
        if isinstance(error, dict):
            error_code = str(error.get("code") or "").lower()

    if status_code == 401:
        return "DeepSeek rejected this API key. Copy a valid key from the DeepSeek platform."
    if status_code == 402 or error_code in {"insufficient_balance", "billing_not_active"}:
        return "DeepSeek has insufficient balance for this request. Check provider billing."
    if status_code == 404:
        return "DeepSeek cannot find this model. Check the model name in BYOK settings."
    if status_code == 429:
        return "DeepSeek is rate-limiting this key. Wait briefly and try again."
    if status_code is not None and status_code >= 500:
        return "DeepSeek is temporarily unavailable. Try again shortly."
    if exc.__class__.__name__ in {"APIConnectionError", "APITimeoutError"}:
        return "ActMail could not reach DeepSeek. Check the endpoint and network, then retry."
    if isinstance(exc, ImportError) and "socksio" in str(exc).lower():
        return "ActMail needs SOCKS proxy support. Reinstall the project dependencies, then retry."
    if status_code == 400:
        return "DeepSeek rejected the request. Check the model and endpoint in BYOK settings."
    return "DeepSeek request failed. Check the key, model, balance, endpoint, and network."


def _usage(response: Any) -> ModelUsage:
    usage = getattr(response, "usage", None)
    return ModelUsage(
        input_tokens=getattr(usage, "prompt_tokens", 0) if usage else 0,
        output_tokens=getattr(usage, "completion_tokens", 0) if usage else 0,
    )


class ByokAIProvider:
    """Small JSON-mode adapter used by mailbox AI product features."""

    def complete_json(
        self,
        config: dict[str, Any],
        *,
        system: str,
        user: str,
        max_tokens: int = 1800,
    ) -> tuple[dict[str, Any], ModelUsage]:
        if not config.get("api_key"):
            raise ByokRequired("Connect DeepSeek in Settings to use live AI")
        try:
            response = _client(config).chat.completions.create(
                model=config.get("model") or DEFAULT_DEEPSEEK_MODEL,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                response_format={"type": "json_object"},
                max_tokens=max_tokens,
                **_json_mode_options(config),
            )
            content = response.choices[0].message.content or ""
            payload = json.loads(content)
            if not isinstance(payload, dict):
                raise ValueError("provider returned a non-object JSON value")
            return payload, _usage(response)
        except ByokRequired:
            raise
        except Exception as exc:  # provider SDK types vary across endpoints
            raise LiveAIUnavailable(_provider_error_message(exc)) from exc

    def test_connection(self, config: dict[str, Any]) -> dict[str, Any]:
        payload, usage = self.complete_json(
            config,
            system="Return JSON only.",
            user='Return exactly {"status":"ok"} as JSON.',
            max_tokens=128,
        )
        if payload.get("status") != "ok":
            raise LiveAIUnavailable("DeepSeek responded but failed the JSON contract check")
        return {
            "status": "connected",
            "model": config.get("model") or DEFAULT_DEEPSEEK_MODEL,
            "usage": usage.model_dump(),
        }


class DeepSeekModel:
    """Existing workflow provider using DeepSeek JSON mode + schema validation."""

    name = "deepseek-byok"

    def __init__(self, config: dict[str, Any]) -> None:
        self._config = config
        self._model = config.get("model") or DEFAULT_DEEPSEEK_MODEL

    def _call(
        self,
        *,
        messages: list[dict[str, str]],
        schema_name: str,
        schema: dict[str, Any],
        repair_context: RepairContext | None,
    ) -> ModelCallResult:
        schema_instruction = (
            f"Return one JSON object named {schema_name} matching this JSON schema. "
            f"Do not add markdown or extra keys: {json.dumps(schema, ensure_ascii=False)}"
        )
        prepared = [*messages]
        prepared[0] = {
            **prepared[0],
            "content": f"{prepared[0]['content']}\n\n{schema_instruction}",
        }
        if repair_context is not None:
            prepared.append(
                {
                    "role": "user",
                    "content": (
                        "Repair the JSON. Validation errors: "
                        + "; ".join(repair_context.validation_errors)
                    ),
                }
            )
        try:
            response = _client(self._config).chat.completions.create(
                model=self._model,
                messages=prepared,
                response_format={"type": "json_object"},
                max_tokens=3200,
                **_json_mode_options(self._config),
            )
            raw = json.loads(response.choices[0].message.content or "{}")
            return ModelCallResult(
                raw_output=raw,
                usage=_usage(response),
                model=self._model,
            )
        except Exception as exc:
            raise LiveAIUnavailable(_provider_error_message(exc)) from exc

    def analyze_email(
        self,
        email: Email,
        prompt_version: str,
        *,
        repair_context: RepairContext | None = None,
    ) -> ModelCallResult:
        return self._call(
            messages=build_analyze_messages(email),
            schema_name="EmailAnalysis",
            schema=EmailAnalysis.model_json_schema(),
            repair_context=repair_context,
        )

    def build_plan(
        self,
        email: Email,
        analysis: EmailAnalysis,
        context: list,
        prompt_version: str,
        *,
        repair_context: RepairContext | None = None,
    ) -> ModelCallResult:
        return self._call(
            messages=build_plan_messages(email, analysis, context),
            schema_name="AgentPlan",
            schema=AgentPlan.model_json_schema(),
            repair_context=repair_context,
        )


class ConfiguredModelProvider:
    """Select DeepSeek at call time, so saving BYOK needs no server restart."""

    name = "configured-provider"

    def __init__(self, settings: SettingsReader) -> None:
        self._settings = settings
        self._fallback = FakeModel()

    def _provider(self):
        config = self._settings.get_provider_settings(include_secret=True)
        if config and config.get("configured"):
            return DeepSeekModel(config)
        return self._fallback

    def analyze_email(self, *args, **kwargs) -> ModelCallResult:
        return self._provider().analyze_email(*args, **kwargs)

    def build_plan(self, *args, **kwargs) -> ModelCallResult:
        return self._provider().build_plan(*args, **kwargs)
