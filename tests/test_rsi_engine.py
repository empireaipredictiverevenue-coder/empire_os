import pytest

from empire_os.rsi_engine import (
    RSIInputHeld,
    evaluate_rsi_cycle,
    run_recursive_improvement,
)


def cycle(cycle_id="rsi-1", baseline_ref="artifact:baseline", candidate_ref="artifact:candidate"):
    return {
        "cycle_id": cycle_id,
        "objective": "Improve grounded audio scene understanding",
        "baseline_ref": baseline_ref,
        "candidate_ref": candidate_ref,
        "outcome_ref": "outcome:verified-001",
        "evaluation_ref": "evaluation:heldout-001",
        "shadow_ref": "shadow:comparison-001",
        "policy_review_ref": "policy:review-001",
        "evaluator_ref": "evaluator:independent-001",
        "candidate_scope": "adapter_candidate",
        "verified_outcome": True,
        "evaluation_passed": True,
        "shadow_passed": True,
        "policy_review_passed": True,
        "synthetic_only": False,
        "independent_evaluator": True,
        "metrics": {
            "event_f1": {"baseline": 0.72, "candidate": 0.81, "direction": "higher"},
            "false_positive_rate": {"baseline": 0.14, "candidate": 0.11, "direction": "lower"},
        },
    }


def test_rsi_cycle_requires_measured_improvement_and_verified_evidence():
    result = evaluate_rsi_cycle(cycle(), evidence_receipt_verifier=lambda _: True)
    assert result["cycle_passed"] is True
    assert result["promotion_state"] == "PROPOSED_FOR_HUMAN_REVIEW"
    assert result["improved_metrics"] == ["event_f1", "false_positive_rate"]
    assert result["production_mutation_performed"] is False
    assert result["model_weights_mutated"] is False
    assert result["execution_authority"] == "none"


def test_rsi_holds_candidate_without_verified_outcome():
    proposal = cycle()
    proposal["verified_outcome"] = False
    result = evaluate_rsi_cycle(proposal, evidence_receipt_verifier=lambda _: True)
    assert result["cycle_passed"] is False
    assert "verified_outcome_required" in result["blockers"]


def test_rsi_holds_candidate_when_regression_is_detected():
    proposal = cycle()
    proposal["metrics"]["false_positive_rate"]["candidate"] = 0.20
    result = evaluate_rsi_cycle(proposal)
    assert result["cycle_passed"] is False
    assert "regression_detected:false_positive_rate" in result["blockers"]


def test_rsi_holds_synthetic_only_or_non_independent_evaluation():
    proposal = cycle()
    proposal["synthetic_only"] = True
    proposal["independent_evaluator"] = False
    result = evaluate_rsi_cycle(proposal)
    assert "synthetic_only_cannot_promote" in result["blockers"]
    assert "independent_evaluator_required" in result["blockers"]


@pytest.mark.parametrize("scope", [
    "model_weights", "policy", "permissions", "identity",
    "security_controls", "budget_controls", "runtime", "infrastructure",
])
def test_rsi_never_self_modifies_protected_systems(scope):
    proposal = cycle()
    proposal["candidate_scope"] = scope
    result = evaluate_rsi_cycle(proposal)
    assert result["cycle_passed"] is False
    assert "protected_change_requires_founder_approval" in result["blockers"]
    assert result["production_mutation_performed"] is False


def test_rsi_recursive_iterations_chain_candidate_into_next_baseline():
    first = cycle("rsi-1", "artifact:baseline", "artifact:candidate-1")
    second = cycle("rsi-2", "artifact:candidate-1", "artifact:candidate-2")
    second["metrics"]["event_f1"] = {
        "baseline": 0.81, "candidate": 0.85, "direction": "higher"
    }
    second["metrics"]["false_positive_rate"] = {
        "baseline": 0.11, "candidate": 0.09, "direction": "lower"
    }
    result = run_recursive_improvement([first, second], max_cycles=2, evidence_receipt_verifier=lambda _: True)
    assert result["cycle_count"] == 2
    assert result["passed_cycle_count"] == 2
    assert result["latest_candidate_ref"] == "artifact:candidate-2"
    assert result["next_cycle_baseline_ref"] == "artifact:candidate-2"
    assert result["promotion_state"] == "PROPOSED_FOR_HUMAN_REVIEW"
    assert result["recursive_execution_performed"] is False


def test_rsi_stops_recursion_on_first_failed_candidate():
    first = cycle("rsi-1", "artifact:baseline", "artifact:candidate-1")
    second = cycle("rsi-2", "artifact:candidate-1", "artifact:candidate-2")
    second["metrics"]["event_f1"]["candidate"] = 0.60
    result = run_recursive_improvement([first, second], max_cycles=2, evidence_receipt_verifier=lambda _: True)
    assert result["cycle_count"] == 2
    assert result["passed_cycle_count"] == 1
    assert result["stop_reason"] == "candidate_held_no_recursive_promotion"
    assert result["promotion_state"] == "HELD"
    assert result["next_cycle_baseline_ref"] is None


def test_rsi_rejects_broken_iteration_chain_and_unbounded_cycles():
    first = cycle("rsi-1", "artifact:baseline", "artifact:candidate-1")
    second = cycle("rsi-2", "artifact:wrong-baseline", "artifact:candidate-2")
    with pytest.raises(RSIInputHeld, match="recursive_baseline"):
        run_recursive_improvement([first, second], max_cycles=2, evidence_receipt_verifier=lambda _: True)
    with pytest.raises(RSIInputHeld, match="max_cycles_out_of_range"):
        run_recursive_improvement([first], max_cycles=11, evidence_receipt_verifier=lambda _: True)


def test_rsi_requires_distinct_candidate_and_baseline():
    proposal = cycle(candidate_ref="artifact:baseline")
    result = evaluate_rsi_cycle(proposal)
    assert "candidate_must_differ_from_baseline" in result["blockers"]


def test_rsi_rejects_non_finite_metrics_and_missing_evidence():
    proposal = cycle()
    proposal["metrics"]["event_f1"]["candidate"] = float("nan")
    with pytest.raises(RSIInputHeld, match="event_f1_candidate_invalid"):
        evaluate_rsi_cycle(proposal)
    proposal = cycle()
    proposal["evaluation_ref"] = ""
    with pytest.raises(RSIInputHeld, match="evaluation_ref_required"):
        evaluate_rsi_cycle(proposal)


def test_rsi_never_trusts_caller_claims_without_internal_receipt_verifier():
    result = evaluate_rsi_cycle(cycle())
    assert result["technical_evaluation_passed"] is True
    assert result["trusted_evidence_receipts_verified"] is False
    assert result["cycle_passed"] is False
    assert "trusted_evidence_receipts_unverified" in result["blockers"]
    assert result["promotion_state"] == "HELD"
