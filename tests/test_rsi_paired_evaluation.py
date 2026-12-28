import pytest
from fastapi import HTTPException

from empire_os.agi_control_api import (
    RSIPairedEvaluationRequest,
    create_agi_control_router,
)


def _endpoint():
    router = create_agi_control_router()
    return next(
        route.endpoint
        for route in router.routes
        if route.path == "/v1/agi-control/rsi/evaluate/paired"
    )


def _rows(provider, model, *, wrong_every=5, latency=120, cost=0.002):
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


def test_paired_evaluation_computes_metrics_without_promotion():
    result = _endpoint()(RSIPairedEvaluationRequest(
        baseline_rows=_rows("baseline-provider", "baseline-model"),
        candidate_rows=_rows(
            "candidate-provider", "candidate-model",
            wrong_every=None, latency=80, cost=0.001,
        ),
    ))
    assert result["available"] is True
    assert result["same_cases_and_labels"] is True
    assert result["metrics"]["accuracy"]["candidate"] > result["metrics"]["accuracy"]["baseline"]
    assert result["metrics"]["candidate"]["mean_latency_ms"] < result["metrics"]["baseline"]["mean_latency_ms"]
    assert result["metrics"]["candidate"]["mean_cost_cents"] < result["metrics"]["baseline"]["mean_cost_cents"]
    assert result["trusted_evidence_receipts_verified"] is False
    assert result["independent_evaluator_verified"] is False
    assert result["promotion_decision"] == "NOT_MADE"
    assert result["model_weight_mutation"] is False
    assert result["execution_authority"] == "none"


def test_paired_evaluation_rejects_unpaired_case_sets():
    baseline = _rows("baseline-provider", "baseline-model")
    candidate = _rows("candidate-provider", "candidate-model")
    candidate[-1]["case_id"] = "not-the-same-case"
    with pytest.raises(HTTPException) as exc:
        _endpoint()(RSIPairedEvaluationRequest(
            baseline_rows=baseline,
            candidate_rows=candidate,
        ))
    assert exc.value.status_code == 422


def test_paired_evaluation_rejects_label_mismatch():
    baseline = _rows("baseline-provider", "baseline-model")
    candidate = _rows("candidate-provider", "candidate-model")
    candidate[0]["ground_truth"] = "negative"
    with pytest.raises(HTTPException) as exc:
        _endpoint()(RSIPairedEvaluationRequest(
            baseline_rows=baseline,
            candidate_rows=candidate,
        ))
    assert exc.value.status_code == 422
    assert "ground_truth_mismatch" in exc.value.detail


def test_paired_evaluation_rejects_duplicate_case_ids():
    baseline = _rows("baseline-provider", "baseline-model")
    baseline[1]["case_id"] = baseline[0]["case_id"]
    with pytest.raises(HTTPException) as exc:
        _endpoint()(RSIPairedEvaluationRequest(
            baseline_rows=baseline,
            candidate_rows=_rows("candidate-provider", "candidate-model"),
        ))
    assert exc.value.status_code == 422
    assert "duplicate_case_id" in exc.value.detail


def test_paired_evaluation_rejects_invalid_confidence():
    baseline = _rows("baseline-provider", "baseline-model")
    baseline[0]["confidence"] = 1.5
    with pytest.raises(HTTPException) as exc:
        _endpoint()(RSIPairedEvaluationRequest(
            baseline_rows=baseline,
            candidate_rows=_rows("candidate-provider", "candidate-model"),
        ))
    assert exc.value.status_code == 422
    assert "confidence_out_of_range" in exc.value.detail
