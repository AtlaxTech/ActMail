"""Live model provider (OpenAI-compatible) — TECH_DESIGN §3.1, §11.

Uses provider-native structured output (response_format json_schema) so the
model is constrained to the EmailAnalysis schema at decode time. Implements
the same ModelProvider protocol as FakeModel, so the gateway and downstream
nodes are identical between fake and live runs.

Module 2 scope: interface + structured-output wiring. Real calls require a
configured provider (OPENAI_API_KEY / OPENAI_BASE_URL). Tests and evals use
FakeModel only; live is opt-in (evals --live).
"""
from __future__ import annotations

import json
import os

from app.domain.analysis import EmailAnalysis
from app.domain.email import Email
from app.domain.plan import AgentPlan
from app.model.base import ModelCallResult, ModelProvider, ModelUsage, RepairContext
from app.model.prompts import build_analyze_messages, build_plan_messages


class LiveModel:
    """OpenAI-compatible provider satisfying the ModelProvider protocol."""

    name = "live-openai-compatible"

    def __init__(
        self,
        *,
        model: str = "gpt-4o-mini",
        base_url: str | None = None,
        api_key: str | None = None,
    ) -> None:
        # Imported lazily so tests that only use FakeModel never require the
        # SDK to be importable, and so domain stays free of provider SDKs.
        import openai

        self._model = model
        self._client = openai.OpenAI(
            base_url=base_url or os.getenv("OPENAI_BASE_URL"),
            api_key=api_key or os.getenv("OPENAI_API_KEY"),
        )

    def analyze_email(
        self,
        email: Email,
        prompt_version: str,
        *,
        repair_context: RepairContext | None = None,
    ) -> ModelCallResult:
        messages = build_analyze_messages(email)
        if repair_context is not None:
            messages.append(
                {
                    "role": "user",
                    "content": (
                        "Your previous output failed schema validation. Fix these "
                        f"errors and return valid JSON only: "
                        f"{repair_context.validation_errors}"
                    ),
                }
            )

        # Provider-native structured output (TECH_DESIGN §11.2: preferred path).
        resp = self._client.chat.completions.create(
            model=self._model,
            messages=messages,
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "EmailAnalysis",
                    "schema": EmailAnalysis.model_json_schema(),
                    "strict": True,
                },
            },
        )
        raw = json.loads(resp.choices[0].message.content)
        usage = ModelUsage(
            input_tokens=resp.usage.prompt_tokens if resp.usage else 0,
            output_tokens=resp.usage.completion_tokens if resp.usage else 0,
        )
        return ModelCallResult(raw_output=raw, usage=usage, model=self._model)

    def build_plan(
        self,
        email: Email,
        analysis,
        context: list,
        prompt_version: str,
        *,
        repair_context: RepairContext | None = None,
    ) -> ModelCallResult:
        messages = build_plan_messages(email, analysis, context)
        if repair_context is not None:
            messages.append(
                {
                    "role": "user",
                    "content": (
                        "Your previous plan failed schema validation. Fix these "
                        f"errors and return valid JSON only: "
                        f"{repair_context.validation_errors}"
                    ),
                }
            )
        resp = self._client.chat.completions.create(
            model=self._model,
            messages=messages,
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "AgentPlan",
                    "schema": AgentPlan.model_json_schema(),
                    "strict": True,
                },
            },
        )
        raw = json.loads(resp.choices[0].message.content)
        usage = ModelUsage(
            input_tokens=resp.usage.prompt_tokens if resp.usage else 0,
            output_tokens=resp.usage.completion_tokens if resp.usage else 0,
        )
        return ModelCallResult(raw_output=raw, usage=usage, model=self._model)
