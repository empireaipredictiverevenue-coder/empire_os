import pytest
from fastapi import HTTPException

from empire_os.agi_control_api import (
    RSILifecycleRequest,
    RSIPairedEvaluationRequest,
    create_agi_control_router,
)
from empire_os.rsi_runtime import RSIAdapters


def _endpoint(router, path):
    return next(route.endpoint for route in router.routes if route.path == path)


def _adapters():
    return RSIAdapters(
        observe=lambda baseline: {"baseline_ref": baseline, "observation_ref": "observation:1", "score": 0.5},
        diagnose=lambda objective, observation: {"weakness": "score_gap"},
        generate_candidate=lambda *args: {
            "artifact_ref": "artifact:candidate",
            "candidate_scope": "prompt_candidate",
            "baseline_ref": "artifact:baseline",
            "observation_ref": "observation:1",
        },
        run_isolated_experiment=lambda *args: {
            "isolation_verified": True,
            "baseline_ref": "artifact:baseline",
            "candidate_ref": "artifact:candidate",
            "experiment_ref": "experiment:1",
            "shadow_passed": True,
            "shadow_ref": "shadow:candidate",
        },
        evaluate_independently=lambda *args: {
            "cycle_id": "cycle-1",
            "baseline_ref": "artifact:baseline",
            "candidate_ref": "artifact:candidate",
            "experiment_ref": "experiment:1",
            "outcome_ref": "outcome:1",
            "evaluation_ref": "evaluation:1",
            "policy_review_ref": "policy:1",
            "evaluator_ref": "independent-evaluator",
            "verified_outcome": True,
            "evaluation_passed": True,
            "policy_review_passed": True,
            "synthetic_only": False,
            "independent_evaluator": True,
            "metrics": {
                "score": {"baseline": 0.5, "candidate": 0.6, "direction": "higher"}
            },
        },
        verify_receipts=lambda cycle: False,
        retain_learning=lambda result: {
            "learning_ref": "learning:1",
            "candidate_ref": "artifact:candidate",
            "baseline_ref": "artifact:baseline",
            "evaluation_ref": "evaluation:1",
            "durable": True,
            "verified": True,
        },
    )


def test_rsi_status_reports_missing_runtime_adapters():
    router = create_agi_control_router()
    result = _endpoint(router, "/v1/agi-control/rsi/status")()
    assert result["ready"] is False
    assert "observe" in result["missing"]
    assert "trusted_receipt_authority" in result["missing"]
    assert result["trusted_receipt_authority_configured"] is False
    assert result["production_mutation_enabled"] is False
    assert result["human_promotion_required"] is True


def test_rsi_run_endpoint_fails_closed_until_adapters_are_wired():
    router = create_agi_control_router()
    endpoint = _endpoint(router, "/v1/agi-control/rsi/run")
    with pytest.raises(HTTPException) as exc:
        endpoint(RSILifecycleRequest(
            objective="Improve task accuracy",
            baseline_ref="artifact:baseline",
        ))
    assert exc.value.status_code == 503
    assert exc.value.detail == "athena_rsi_runtime_not_configured"


def test_rsi_run_endpoint_requires_trusted_receipt_authority():
    router = create_agi_control_router(rsi_adapters=_adapters())
    endpoint = _endpoint(router, "/v1/agi-control/rsi/run")
    with pytest.raises(HTTPException) as exc:
        endpoint(RSILifecycleRequest(
            objective="Improve task accuracy",
            baseline_ref="artifact:baseline",
        ))
    assert exc.value.status_code == 503
    assert exc.value.detail == "athena_rsi_receipt_authority_not_configured"


def test_rsi_run_endpoint_executes_injected_lifecycle():
    router = create_agi_control_router(
        rsi_adapters=_adapters(),
        rsi_receipt_verifier=lambda cycle: True,
    )
    endpoint = _endpoint(router, "/v1/agi-control/rsi/run")
    result = endpoint(RSILifecycleRequest(
        objective="Improve task accuracy",
        baseline_ref="artifact:baseline",
        max_cycles=1,
    ))
    assert result["status"] == "PROPOSED_FOR_HUMAN_REVIEW"
    assert result["completed_cycles"] == 1
    assert result["production_mutation_performed"] is False


def _paired_rows(provider, model, *, wrong_every=5, latency=120, cost=0.002):
    rows = []
    for index in range(20):
        label = "positive" if index % 2 == 0 else "negative"
        predicted = label
        if wrong_every and index % wrong_every == 0:
            predicted = "negative" if label == "positive" else "positive"
        rows.append({
            "case_id": f"case-{index}",
            "task_key": "reply_classification",
            "provider_key": provider,
            "model_key": model,
            "ground_truth": label,
            "predicted": predicted,
            "confidence": 0.9 if predicted == label else 0.6,
            "latency_ms": latency + index,
            "input_tokens": 100,
            "cost_cents": cost,
            "source_ref": f"holdout:{index}",
        })
    return rows


def test_paired_evaluation_endpoint_computes_metrics_without_promotion():
    endpoint = _endpoint(
        create_agi_control_router(),
        "/v1/agi-control/rsi/evaluate/paired",
    )
    result = endpoint(RSIPairedEvaluationRequest(
        baseline_rows=_paired_rows("baseline-provider", "baseline-model"),
        candidate_rows=_paired_rows(
            "candidate-provider", "candidate-model",
            wrong_every=None, latency=80, cost=0.001,
        ),
    ))
    assert result["available"] is True
    assert result["same_cases_and_labels"] is True
    assert result["metrics"]["accuracy"]["candidate"] > result["metrics"]["accuracy"]["baseline"]
    assert result["trusted_evidence_receipts_verified"] is False
    assert result["independent_evaluator_verified"] is False
    assert result["promotion_decision"] == "NOT_MADE"


def test_paired_evaluation_endpoint_rejects_unpaired_case_sets():
    baseline = _paired_rows("baseline-provider", "baseline-model")
    candidate = _paired_rows("candidate-provider", "candidate-model")
    candidate[-1]["case_id"] = "not-the-same-case"
    endpoint = _endpoint(
        create_agi_control_router(),
        "/v1/agi-control/rsi/evaluate/paired",
    )
    with pytest.raises(HTTPException) as exc:
        endpoint(RSIPairedEvaluationRequest(
            baseline_rows=baseline,
            candidate_rows=candidate,
        ))
    assert exc.value.status_code == 422
