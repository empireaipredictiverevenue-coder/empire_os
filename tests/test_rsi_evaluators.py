import pytest

from empire_os.rsi_evaluators import build_paired_decision_evaluation


def rows(provider, model, *, wrong_every=10, latency=100, cost=0.001):
    result = []
    for i in range(20):
        truth = "positive" if i % 2 == 0 else "negative"
        predicted = truth
        if wrong_every and i % wrong_every == 0:
            predicted = "negative" if truth == "positive" else "positive"
        result.append({
            "case_id": f"case-{i}",
            "task_key": "reply_classification",
            "provider_key": provider,
            "model_key": model,
            "ground_truth": truth,
            "predicted": predicted,
            "confidence": 0.9 if predicted == truth else 0.6,
            "latency_ms": latency + i,
            "input_tokens": 100,
            "cost_cents": cost,
            "source_ref": f"holdout:{i}",
        })
    return result


def test_paired_decision_evaluation_uses_identical_cases_and_computes_metrics():
    baseline = rows("incumbent", "model-a", wrong_every=5, latency=150, cost=0.002)
    candidate = rows("candidate", "model-b", wrong_every=None, latency=90, cost=0.001)
    result = build_paired_decision_evaluation(baseline, candidate)
    assert result["available"] is True
    assert result["same_cases_and_labels"] is True
    assert result["metrics"]["accuracy"]["candidate"] > result["metrics"]["accuracy"]["baseline"]
    assert result["metrics"]["p95_latency_ms"]["candidate"] < result["metrics"]["p95_latency_ms"]["baseline"]
    assert "cost_per_million_input_tokens_cents" in result["metrics"]
    assert result["trusted_evidence_receipts_verified"] is False
    assert result["independent_evaluator_verified"] is False
    assert result["promotion_decision"] == "NOT_MADE"


def test_paired_evaluation_rejects_different_case_sets():
    baseline = rows("incumbent", "model-a")
    candidate = rows("candidate", "model-b")
    candidate[-1]["case_id"] = "different-case"
    with pytest.raises(ValueError, match="case_set_mismatch"):
        build_paired_decision_evaluation(baseline, candidate)


def test_paired_evaluation_rejects_label_mismatch():
    baseline = rows("incumbent", "model-a")
    candidate = rows("candidate", "model-b")
    candidate[0]["ground_truth"] = "negative"
    with pytest.raises(ValueError, match="label_mismatch"):
        build_paired_decision_evaluation(baseline, candidate)


def test_paired_evaluation_holds_when_sample_count_is_too_small():
    baseline = rows("incumbent", "model-a")[:5]
    candidate = rows("candidate", "model-b")[:5]
    result = build_paired_decision_evaluation(baseline, candidate)
    assert result["available"] is False
    assert result["reason"] == "insufficient_paired_samples"
