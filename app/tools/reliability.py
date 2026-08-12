"""Retry classification, idempotency journal contracts, and failure injection."""
from __future__ import annotations

import random
import time
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol

from app.domain.enums import ToolName


class ExecutionStatus(StrEnum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


@dataclass(frozen=True)
class ExecutionRecord:
    idempotency_key: str
    run_id: str
    action_id: str
    tool: ToolName
    canonical_args: str
    attempt: int
    status: ExecutionStatus
    receipt: dict | None = None
    error_code: str | None = None
    retryable: bool = False


class ExecutionJournal(Protocol):
    def get(self, idempotency_key: str) -> ExecutionRecord | None: ...

    def begin(
        self,
        *,
        idempotency_key: str,
        run_id: str,
        action_id: str,
        tool: ToolName,
        canonical_args: str,
    ) -> ExecutionRecord: ...

    def succeed(self, idempotency_key: str, receipt: dict) -> ExecutionRecord: ...

    def fail(
        self,
        idempotency_key: str,
        *,
        error_code: str,
        retryable: bool,
    ) -> ExecutionRecord: ...


class InMemoryExecutionJournal:
    def __init__(self) -> None:
        self._records: dict[str, ExecutionRecord] = {}

    def get(self, idempotency_key: str) -> ExecutionRecord | None:
        return self._records.get(idempotency_key)

    def begin(
        self,
        *,
        idempotency_key: str,
        run_id: str,
        action_id: str,
        tool: ToolName,
        canonical_args: str,
    ) -> ExecutionRecord:
        current = self._records.get(idempotency_key)
        attempt = 1 if current is None else current.attempt + 1
        record = ExecutionRecord(
            idempotency_key=idempotency_key,
            run_id=run_id,
            action_id=action_id,
            tool=tool,
            canonical_args=canonical_args,
            attempt=attempt,
            status=ExecutionStatus.RUNNING,
        )
        self._records[idempotency_key] = record
        return record

    def succeed(self, idempotency_key: str, receipt: dict) -> ExecutionRecord:
        current = self._records[idempotency_key]
        record = ExecutionRecord(
            **{
                **current.__dict__,
                "status": ExecutionStatus.SUCCEEDED,
                "receipt": receipt,
                "error_code": None,
                "retryable": False,
            }
        )
        self._records[idempotency_key] = record
        return record

    def fail(
        self,
        idempotency_key: str,
        *,
        error_code: str,
        retryable: bool,
    ) -> ExecutionRecord:
        current = self._records[idempotency_key]
        record = ExecutionRecord(
            **{
                **current.__dict__,
                "status": ExecutionStatus.FAILED,
                "error_code": error_code,
                "retryable": retryable,
            }
        )
        self._records[idempotency_key] = record
        return record


class ToolExecutionError(Exception):
    code = "TOOL_EXECUTION_ERROR"
    retryable = False


class TransientToolError(ToolExecutionError):
    code = "TOOL_TEMPORARILY_UNAVAILABLE"
    retryable = True


class PermanentToolError(ToolExecutionError):
    code = "TOOL_PERMANENT_FAILURE"
    retryable = False


class ToolArgsInvalid(PermanentToolError):
    """Semantically invalid arguments stopped before an adapter side effect."""

    code = "TOOL_ARGS_INVALID"


class SimulatedCrashAfterSideEffect(RuntimeError):
    """The adapter committed, but the execution journal did not record success."""


class FailureMode(StrEnum):
    TRANSIENT_BEFORE_EFFECT = "transient_before_effect"
    PERMANENT_BEFORE_EFFECT = "permanent_before_effect"
    CRASH_AFTER_EFFECT = "crash_after_effect"


@dataclass
class FailureInjector:
    """Deterministic queue of failures; tests opt in explicitly."""

    rules: dict[ToolName, list[FailureMode]] = field(default_factory=dict)

    def add(self, tool: ToolName, mode: FailureMode) -> None:
        self.rules.setdefault(tool, []).append(mode)

    def replace(self, tool: ToolName, modes: list[FailureMode]) -> None:
        """Arm one deterministic demo scenario without stacking old clicks."""
        self.rules[tool] = list(modes)

    def clear(self) -> None:
        self.rules.clear()

    def before(self, tool: ToolName) -> None:
        mode = self._peek(tool)
        if mode == FailureMode.TRANSIENT_BEFORE_EFFECT:
            self._pop(tool)
            raise TransientToolError("simulated transient adapter failure")
        if mode == FailureMode.PERMANENT_BEFORE_EFFECT:
            self._pop(tool)
            raise PermanentToolError("simulated permanent adapter failure")

    def after(self, tool: ToolName) -> None:
        if self._peek(tool) == FailureMode.CRASH_AFTER_EFFECT:
            self._pop(tool)
            raise SimulatedCrashAfterSideEffect(
                "simulated crash after external commit and before local receipt"
            )

    def _peek(self, tool: ToolName) -> FailureMode | None:
        queue = self.rules.get(tool, [])
        return queue[0] if queue else None

    def _pop(self, tool: ToolName) -> FailureMode:
        return self.rules[tool].pop(0)


@dataclass
class RetryPolicy:
    """Bounded exponential backoff with jitter (TECH_DESIGN §12.1)."""

    max_attempts: int = 2
    base_delay_seconds: float = 0.01
    max_delay_seconds: float = 0.05
    jitter_ratio: float = 0.2

    def wait_after(self, attempt: int) -> float:
        base = min(
            self.max_delay_seconds,
            self.base_delay_seconds * (2 ** max(0, attempt - 1)),
        )
        delay = base + random.random() * base * self.jitter_ratio
        time.sleep(delay)
        return delay
