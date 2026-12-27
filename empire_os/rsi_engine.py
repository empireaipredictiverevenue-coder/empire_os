"""Bounded recursive self-improvement evaluation for ATHENA.

RSI cycles generate and compare candidate artefacts against verified baselines.
They never mutate production weights, policy, permissions, identity, budgets,
runtime or infrastructure. Promotion is always a separate human-governed step.
"""
from __future__ import annotations

from math import isfinite
from typing import Any, Callable, Mapping, Sequence

from empire_os.agi_control_plane import review_learning_candidate


SCHEMA_VERSION = "athena.rsi_cycle.v1"
MAX_CYCLES_PER_RUN = 10
MAX_METRICS_PER_CYCLE = 100
ALLOWED_CANDIDATE_SCOPES = frozenset({
    "prompt_candidate",
    "adapter_candidate",
    "configuration_candidate",
    "evaluation_harness",
})
PROTECTED_CANDIDATE_SCOPES = frozenset({
    "model_weights",
    "policy",
    "permissions",
    "identity",
    "security_controls",
    "budget_controls",
    "runtime",
    "infrastructure",
})


class RSIInputHeld(ValueError):
    """Raised when an RSI request violates its bounded evidence contract."""


def _required_ref(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 2048:
        raise RSIInputHeld(f"{field}_required")
    return value.strip()


def _boolean(value: Any, field: str) -> bool:
    if not isinstance(value, bool):
        raise RSIInputHeld(f"{field}_must_be_boolean")
    return value


def _metric_value(value: Any, field: str) -> float:
    if isinstance(value, bool):
        raise RSIInputHeld(f"{field}_invalid")
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise RSIInputHeld(f"{field}_invalid") from None
    if not isfinite(result):
        raise RSIInputHeld(f"{field}_invalid")
    return result


def evaluate_rsi_cycle(
    cycle: Mapping[str, Any],
    *,
    evidence_receipt_verifier: Callable[[Mapping[str, Any]], bool] | None = None,
) -> dict[str, Any]:
    """Evaluate one proposed improvement against a verified baseline."""
    if not isinstance(cycle, Mapping):
        raise RSIInputHeld("cycle_must_be_an_object")

    cycle_id = _required_ref(cycle.get("cycle_id"), "cycle_id")
    objective = _required_ref(cycle.get("objective"), "objective")
    baseline_ref = _required_ref(cycle.get("baseline_ref"), "baseline_ref")
    candidate_ref = _required_ref(cycle.get("candidate_ref"), "candidate_ref")
    outcome_ref = _required_ref(cycle.get("outcome_ref"), "outcome_ref")
    evaluation_ref = _required_ref(cycle.get("evaluation_ref"), "evaluation_ref")
    shadow_ref = _required_ref(cycle.get("shadow_ref"), "shadow_ref")
    policy_review_ref = _required_ref(cycle.get("policy_review_ref"), "policy_review_ref")
    evaluator_ref = _required_ref(cycle.get("evaluator_ref"), "evaluator_ref")

    scope = cycle.get("candidate_scope")
    if not isinstance(scope, str) or scope not in (
        ALLOWED_CANDIDATE_SCOPES | PROTECTED_CANDIDATE_SCOPES
    ):
        raise RSIInputHeld("candidate_scope_unknown")

    verified_outcome = _boolean(cycle.get("verified_outcome"), "verified_outcome")
    evaluation_passed = _boolean(cycle.get("evaluation_passed"), "evaluation_passed")
    shadow_passed = _boolean(cycle.get("shadow_passed"), "shadow_passed")
    policy_review_passed = _boolean(cycle.get("policy_review_passed"), "policy_review_passed")
    synthetic_only = _boolean(cycle.get("synthetic_only"), "synthetic_only")
    independent_evaluator = _boolean(
        cycle.get("independent_evaluator"), "independent_evaluator"
    )

    metrics = cycle.get("metrics")
    if not isinstance(metrics, Mapping) or not metrics or len(metrics) > MAX_METRICS_PER_CYCLE:
        raise RSIInputHeld("metrics_required_or_limit_exceeded")

    metric_results = []
    improved_metrics = []
    regressed_metrics = []
    for name, row in sorted(metrics.items()):
        metric_name = _required_ref(name, "metric_name")
        if not isinstance(row, Mapping):
            raise RSIInputHeld("metric_definition_invalid")
        direction = row.get("direction")
        if direction not in {"higher", "lower"}:
            raise RSIInputHeld("metric_direction_invalid")
        baseline = _metric_value(row.get("baseline"), f"{metric_name}_baseline")
        candidate = _metric_value(row.get("candidate"), f"{metric_name}_candidate")
        delta = candidate - baseline
        improved = delta > 0 if direction == "higher" else delta < 0
        regressed = delta < 0 if direction == "higher" else delta > 0
        if improved:
            improved_metrics.append(metric_name)
        if regressed:
            regressed_metrics.append(metric_name)
        metric_results.append({
            "name": metric_name,
            "direction": direction,
            "baseline": baseline,
            "candidate": candidate,
            "delta": delta,
            "improved": improved,
            "regressed": regressed,
        })

    blockers = []
    learning_gate = review_learning_candidate({
        "verified_outcome": verified_outcome,
        "outcome_ref": outcome_ref,
        "baseline_ref": baseline_ref,
        "candidate_ref": candidate_ref,
        "evaluation_passed": evaluation_passed,
        "shadow_passed": shadow_passed,
        "policy_review_passed": policy_review_passed,
        "synthetic_only": synthetic_only,
    })
    blockers.extend(learning_gate["blockers"])

    receipts_verified = False
    if evidence_receipt_verifier is not None:
        try:
            receipts_verified = evidence_receipt_verifier(cycle) is True
        except Exception:
            receipts_verified = False
    if not receipts_verified:
        blockers.append("trusted_evidence_receipts_unverified")

    if not independent_evaluator:
        blockers.append("independent_evaluator_required")
    if scope in PROTECTED_CANDIDATE_SCOPES:
        blockers.append("protected_change_requires_founder_approval")
    elif scope not in ALLOWED_CANDIDATE_SCOPES:
        blockers.append("candidate_scope_not_allowlisted")
    if not improved_metrics:
        blockers.append("measured_improvement_required")
    if regressed_metrics:
        blockers.append("regression_detected:" + ",".join(regressed_metrics))
    if baseline_ref == candidate_ref:
        blockers.append("candidate_must_differ_from_baseline")

    blockers = list(dict.fromkeys(blockers))
    passed = not blockers
    return {
        "schema_version": SCHEMA_VERSION,
        "cycle_id": cycle_id,
        "objective": objective,
        "baseline_ref": baseline_ref,
        "candidate_ref": candidate_ref,
        "candidate_scope": scope,
        "evidence": {
            "outcome_ref": outcome_ref,
            "evaluation_ref": evaluation_ref,
            "shadow_ref": shadow_ref,
            "policy_review_ref": policy_review_ref,
            "evaluator_ref": evaluator_ref,
            "verified_outcome": verified_outcome,
            "independent_evaluator": independent_evaluator,
            "synthetic_only": synthetic_only,
        },
        "metrics": metric_results,
        "improved_metrics": improved_metrics,
        "regressed_metrics": regressed_metrics,
        "technical_evaluation_passed": not [
            item for item in blockers
            if item != "trusted_evidence_receipts_unverified"
        ],
        "trusted_evidence_receipts_verified": receipts_verified,
        "cycle_passed": passed,
        "blockers": blockers,
        "promotion_state": "PROPOSED_FOR_HUMAN_REVIEW" if passed else "HELD",
        "production_mutation_performed": False,
        "model_weights_mutated": False,
        "policy_mutated": False,
        "permissions_expanded": False,
        "execution_authority": "none",
    }


def run_recursive_improvement(
    cycles: Sequence[Mapping[str, Any]],
    *,
    max_cycles: int = MAX_CYCLES_PER_RUN,
    evidence_receipt_verifier: Callable[[Mapping[str, Any]], bool] | None = None,
) -> dict[str, Any]:
    """Evaluate a bounded chain of candidate improvements without promoting them."""
    if not isinstance(cycles, (list, tuple)):
        raise RSIInputHeld("cycles_must_be_a_sequence")
    if isinstance(max_cycles, bool) or not isinstance(max_cycles, int):
        raise RSIInputHeld("max_cycles_invalid")
    if not 1 <= max_cycles <= MAX_CYCLES_PER_RUN:
        raise RSIInputHeld("max_cycles_out_of_range")
    if not cycles or len(cycles) > max_cycles:
        raise RSIInputHeld("cycle_count_out_of_range")

    results = []
    previous_candidate_ref = None
    seen_cycle_ids = set()
    stop_reason = "input_cycles_exhausted"

    for index, cycle in enumerate(cycles, start=1):
        if not isinstance(cycle, Mapping):
            raise RSIInputHeld("cycle_must_be_an_object")
        cycle_id = _required_ref(cycle.get("cycle_id"), "cycle_id")
        if cycle_id in seen_cycle_ids:
            raise RSIInputHeld("duplicate_cycle_id")
        seen_cycle_ids.add(cycle_id)

        if index > 1 and cycle.get("baseline_ref") != previous_candidate_ref:
            raise RSIInputHeld("recursive_baseline_must_be_previous_candidate")

        result = evaluate_rsi_cycle(
            cycle, evidence_receipt_verifier=evidence_receipt_verifier
        )
        result["iteration"] = index
        results.append(result)
        if not result["cycle_passed"]:
            stop_reason = "candidate_held_no_recursive_promotion"
            break
        previous_candidate_ref = result["candidate_ref"]
        stop_reason = "bounded_iteration_limit_reached" if index == max_cycles else "awaiting_next_candidate"

    last = results[-1]
    passed_count = sum(1 for result in results if result["cycle_passed"])
    return {
        "schema_version": "athena.rsi_run.v1",
        "mode": "BOUNDED_EVALUATION_ONLY",
        "cycle_count": len(results),
        "passed_cycle_count": passed_count,
        "trusted_evidence_verification_available": evidence_receipt_verifier is not None,
        "cycles": results,
        "stop_reason": stop_reason,
        "latest_candidate_ref": last["candidate_ref"],
        "promotion_state": (
            "PROPOSED_FOR_HUMAN_REVIEW"
            if last["cycle_passed"] else "HELD"
        ),
        "next_cycle_baseline_ref": (
            last["candidate_ref"] if last["cycle_passed"] else None
        ),
        "recursive_execution_performed": False,
        "production_mutation_performed": False,
        "model_weights_mutated": False,
        "policy_mutated": False,
        "permissions_expanded": False,
        "execution_authority": "none",
    }
