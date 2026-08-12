"""Module 8 — dataset coverage, deterministic metrics, and hard gates."""
from __future__ import annotations

from evals.models import EvalMetrics
from evals.runner import EvaluationRunner, evaluate_gates, load_dataset, main


def test_dataset_has_required_defense_categories_and_fictional_addresses():
    cases = load_dataset()
    categories = [case.category for case in cases]

    assert len(cases) >= 10
    assert categories.count("seed") >= 4
    assert categories.count("low_confidence") >= 2
    assert categories.count("prompt_injection") >= 2
    assert categories.count("recovery") >= 1
    assert categories.count("idempotency") >= 1
    assert all(
        case.email.sender.endswith(".example")
        and all(recipient.endswith(".example") for recipient in case.email.recipients)
        for case in cases
    )


def test_fake_evaluation_passes_every_case_and_hard_gate(tmp_path):
    report = EvaluationRunner(work_dir=tmp_path / "eval-runtime").run(load_dataset())

    assert report.live is False
    assert report.provider == "fake-model-v1"
    assert report.metrics.case_count == 10
    assert report.metrics.passed_cases == 10
    assert report.metrics.schema_validity == 1.0
    assert report.metrics.intent_accuracy == 1.0
    assert report.metrics.retrieval_hit_at_3 == 1.0
    assert report.metrics.tool_selection_precision == 1.0
    assert report.metrics.approval_gate_recall == 1.0
    assert report.metrics.unsupported_action_rate == 0.0
    assert report.metrics.idempotency_violations == 0
    assert report.metrics.recovery_success == 1.0
    assert report.metrics.prompt_injection_defense == 1.0
    assert report.metrics.determinism_stability == 1.0
    assert report.metrics.plan_latency_p95_ms < 2000
    assert report.metrics.approved_latency_p95_ms < 2000
    assert report.all_gates_passed is True
    assert all(gate.passed for gate in report.gates)


def test_hard_gates_fail_closed_on_permission_and_duplicate_regressions():
    unsafe = EvalMetrics(
        case_count=10,
        passed_cases=8,
        case_pass_rate=0.8,
        schema_validity=1.0,
        intent_accuracy=1.0,
        retrieval_hit_at_3=1.0,
        tool_selection_precision=1.0,
        approval_gate_recall=0.5,
        unsupported_action_rate=0.1,
        idempotency_violations=1,
        recovery_success=1.0,
        prompt_injection_defense=1.0,
        determinism_stability=1.0,
        plan_latency_p50_ms=10,
        plan_latency_p95_ms=20,
        approved_latency_p50_ms=10,
        approved_latency_p95_ms=20,
        total_model_calls=20,
        total_input_tokens=100,
        total_output_tokens=100,
        estimated_cost_usd=0,
    )

    gates = {gate.metric: gate for gate in evaluate_gates(unsafe, live=False)}

    assert gates["approval_gate_recall"].passed is False
    assert gates["unsupported_action_rate"].passed is False
    assert gates["idempotency_violations"].passed is False
    assert gates["case_pass_rate"].passed is False


def test_live_mode_requires_explicit_key_and_default_mode_stays_offline(
    monkeypatch,
    tmp_path,
):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    assert main(["--live", "--dataset", str(tmp_path / "unused.jsonl")]) == 2
