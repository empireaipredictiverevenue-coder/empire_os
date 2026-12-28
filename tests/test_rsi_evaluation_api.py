import pytest
from fastapi import HTTPException

from empire_os.agi_control_api import (
    RSIPairedEvaluationRequest,
    create_agi_control_router,
)


def _endpoint(router, path):
    return next(route.endpoint for route in router.routes if route.path == path)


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


def test_paired_evaluation_endpoint_computes_metrics_without_promotion():
    endpoint = _endpoint(
        create_agi_control_router(),
        "/v1/agi-control/rsi/evaluate/paired",
    )
    result = endpoint(RSIPairedEvaluationRequest(
        baseline_rows=_rows("baseline-provider", "baseline-model"),
        candidate_rows=_rows(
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
    baseline = _rows("baseline-provider", "baseline-model")
    candidate = _rows("candidate-provider", "candidate-model")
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
