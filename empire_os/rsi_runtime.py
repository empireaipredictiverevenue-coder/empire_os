"""Executable, adapter-driven RSI lifecycle for ATHENA.

This is the orchestration layer missing from the evaluation-only RSI engine.
All external capabilities are injected by existing EmpireOS owners. The
runtime never invents evidence, executes production mutations, or promotes
a candidate. Experiments must be isolated/shadow operations.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Mapping

from empire_os.rsi_engine import (
    MAX_CYCLES_PER_RUN,
    RSIInputHeld,
    evaluate_rsi_cycle,
)


@dataclass(frozen=True)
class RSIAdapters:
    """Existing-system adapters. No adapter is silently replaced by a mock."""

    observe: Callable[[str], Mapping[str, Any]]
    diagnose: Callable[[str, Mapping[str, Any]], Mapping[str, Any]]
    generate_candidate: Callable[[str, Mapping[str, Any], Mapping[str, Any]], Mapping[str, Any]]
    run_isolated_experiment: Callable[[Mapping[str, Any], Mapping[str, Any]], Mapping[str, Any]]
    evaluate_independently: Callable[[Mapping[str, Any], Mapping[str, Any]], Mapping[str, Any]]
    verify_receipts: Callable[[Mapping[str, Any]], bool]
    retain_learning: Callable[[Mapping[str, Any]], Mapping[str, Any]]


class RSIAdapterUnavailable(RuntimeError):
    """Raised when a required owner-owned capability is not connected."""


REQUIRED_ADAPTERS = (
    "observe", "diagnose", "generate_candidate", "run_isolated_experiment",
    "evaluate_independently", "verify_receipts", "retain_learning",
)


def _object(value: Any, name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping) or not value:
        raise RSIInputHeld(f"{name}_must_be_nonempty_object")
    return value


def _ref(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 2048:
        raise RSIInputHeld(f"{name}_required")
    return value.strip()


def _call(adapter: Callable[..., Any], name: str, *args: Any) -> Any:
    try:
        return adapter(*args)
    except RSIInputHeld:
        raise
    except Exception as exc:
        # Do not expose adapter exception text, which may contain secrets.
        raise RSIAdapterUnavailable(f"{name}_adapter_failed") from exc


def validate_rsi_adapters(adapters: RSIAdapters | None) -> dict[str, Any]:
    if not isinstance(adapters, RSIAdapters):
        return {
            "ready": False,
            "missing": list(REQUIRED_ADAPTERS),
            "execution_authority": "none",
        }
    missing = [
        name for name in REQUIRED_ADAPTERS
        if not callable(getattr(adapters, name, None))
    ]
    return {
        "ready": not missing,
        "missing": missing,
        "execution_authority": "none",
    }


def run_rsi_lifecycle(
    *,
    objective: str,
    baseline_ref: str,
    adapters: RSIAdapters | None,
    max_cycles: int = 1,
) -> dict[str, Any]:
    """Run bounded improvement cycles using real, injected owner adapters.

    Each iteration observes current performance, diagnoses a weakness,
    creates a candidate artefact, runs an isolated experiment, requests an
    independent evaluation, verifies trusted receipts, then retains learning.
    A failed/held cycle stops recursion. No production state is changed.
    """
    if not isinstance(objective, str) or not objective.strip() or len(objective) > 2048:
        raise RSIInputHeld("objective_required")
    baseline = _ref(baseline_ref, "baseline_ref")
    if isinstance(max_cycles, bool) or not isinstance(max_cycles, int):
        raise RSIInputHeld("max_cycles_invalid")
    if not 1 <= max_cycles <= MAX_CYCLES_PER_RUN:
        raise RSIInputHeld("max_cycles_out_of_range")

    readiness = validate_rsi_adapters(adapters)
    if not readiness["ready"]:
        return {
            "schema_version": "athena.rsi_lifecycle.v1",
            "status": "BLOCKED",
            "objective": objective.strip(),
            "cycles": [],
            "completed_cycles": 0,
            "blockers": ["required_rsi_adapters_unavailable"],
            "missing_adapters": readiness["missing"],
            "production_mutation_performed": False,
            "execution_authority": "none",
        }

    assert adapters is not None
    history: list[dict[str, Any]] = []
    learning_receipts: list[dict[str, Any]] = []
    stop_reason = "cycle_limit_reached"

    for iteration in range(1, max_cycles + 1):
        observation = _object(
            _call(adapters.observe, "observe", baseline), "observation"
        )
        if _ref(observation.get("baseline_ref"), "observation_baseline_ref") != baseline:
            raise RSIInputHeld("observation_baseline_provenance_mismatch")
        observation_ref = _ref(
            observation.get("observation_ref"), "observation_ref"
        )
        diagnosis = _object(
            _call(adapters.diagnose, "diagnose", objective, observation),
            "diagnosis",
        )
        candidate = _object(
            _call(adapters.generate_candidate, "generate_candidate",
                  objective, diagnosis, observation),
            "candidate",
        )
        candidate_ref = _ref(candidate.get("artifact_ref"), "candidate_artifact_ref")
        candidate_scope = _ref(candidate.get("candidate_scope"), "candidate_scope")
        if candidate_scope not in {
            "prompt_candidate", "adapter_candidate",
            "configuration_candidate", "evaluation_harness",
        }:
            return {
                "schema_version": "athena.rsi_lifecycle.v1",
                "status": "HELD",
                "objective": objective.strip(),
                "cycles": history,
                "completed_cycles": len(history),
                "blockers": ["candidate_scope_not_allowlisted"],
                "stop_reason": "candidate_scope_not_allowlisted",
                "production_mutation_performed": False,
                "execution_authority": "none",
            }
        if _ref(candidate.get("baseline_ref"), "candidate_baseline_ref") != baseline:
            raise RSIInputHeld("candidate_baseline_provenance_mismatch")
        if _ref(candidate.get("observation_ref"), "candidate_observation_ref") != observation_ref:
            raise RSIInputHeld("candidate_observation_provenance_mismatch")
        if candidate_ref == baseline:
            raise RSIInputHeld("candidate_must_differ_from_baseline")

        experiment = _object(
            _call(adapters.run_isolated_experiment, "run_isolated_experiment",
                  candidate, observation),
            "experiment",
        )
        if _ref(experiment.get("baseline_ref"), "experiment_baseline_ref") != baseline:
            raise RSIInputHeld("experiment_baseline_provenance_mismatch")
        if _ref(experiment.get("candidate_ref"), "experiment_candidate_ref") != candidate_ref:
            raise RSIInputHeld("experiment_candidate_provenance_mismatch")
        experiment_ref = _ref(experiment.get("experiment_ref"), "experiment_ref")
        if experiment.get("isolation_verified") is not True:
            stop_reason = "isolated_experiment_not_verified"
            history.append({
                "iteration": iteration,
                "candidate_ref": candidate_ref,
                "status": "HELD",
                "blockers": [stop_reason],
            })
            break

        evaluation = _object(
            _call(adapters.evaluate_independently, "evaluate_independently",
                  candidate, experiment),
            "independent_evaluation",
        )
        if _ref(evaluation.get("baseline_ref"), "evaluation_baseline_ref") != baseline:
            raise RSIInputHeld("evaluation_baseline_provenance_mismatch")
        if _ref(evaluation.get("candidate_ref"), "evaluation_candidate_ref") != candidate_ref:
            raise RSIInputHeld("evaluation_candidate_provenance_mismatch")
        if _ref(evaluation.get("experiment_ref"), "evaluation_experiment_ref") != experiment_ref:
            raise RSIInputHeld("evaluation_experiment_provenance_mismatch")
        if evaluation.get("independent_evaluator") is not True:
            stop_reason = "independent_evaluator_required"
            history.append({
                "iteration": iteration,
                "candidate_ref": candidate_ref,
                "status": "HELD",
                "blockers": [stop_reason],
            })
            break

        cycle = {
            "cycle_id": _ref(evaluation.get("cycle_id"), "cycle_id"),
            "objective": objective.strip(),
            "baseline_ref": baseline,
            "candidate_ref": candidate_ref,
            "outcome_ref": _ref(evaluation.get("outcome_ref"), "outcome_ref"),
            "evaluation_ref": _ref(evaluation.get("evaluation_ref"), "evaluation_ref"),
            "shadow_ref": _ref(experiment.get("shadow_ref"), "shadow_ref"),
            "policy_review_ref": _ref(evaluation.get("policy_review_ref"), "policy_review_ref"),
            "evaluator_ref": _ref(evaluation.get("evaluator_ref"), "evaluator_ref"),
            "candidate_scope": candidate_scope,
            "verified_outcome": evaluation.get("verified_outcome"),
            "evaluation_passed": evaluation.get("evaluation_passed"),
            "shadow_passed": experiment.get("shadow_passed"),
            "policy_review_passed": evaluation.get("policy_review_passed"),
            "synthetic_only": evaluation.get("synthetic_only"),
            "independent_evaluator": evaluation.get("independent_evaluator"),
            "metrics": evaluation.get("metrics"),
            "evidence_receipt": evaluation.get("evidence_receipt"),
        }
        result = evaluate_rsi_cycle(
            cycle,
            evidence_receipt_verifier=lambda _: (
                _call(adapters.verify_receipts, "verify_receipts", cycle) is True
            ),
        )
        history.append({"iteration": iteration, **result})
        if not result["cycle_passed"]:
            stop_reason = "candidate_held_no_recursive_promotion"
            break

        retained = _object(
            _call(adapters.retain_learning, "retain_learning", result),
            "learning_receipt",
        )
        learning_ref = _ref(retained.get("learning_ref"), "learning_ref")
        if (
            _ref(retained.get("candidate_ref"), "learning_candidate_ref") != candidate_ref
            or _ref(retained.get("baseline_ref"), "learning_baseline_ref") != baseline
            or _ref(retained.get("evaluation_ref"), "learning_evaluation_ref")
            != cycle["evaluation_ref"]
        ):
            raise RSIInputHeld("learning_receipt_provenance_mismatch")
        if retained.get("durable") is not True or retained.get("verified") is not True:
            stop_reason = "durable_learning_receipt_not_verified"
            history[-1]["cycle_passed"] = False
            history[-1]["promotion_state"] = "HELD"
            history[-1]["blockers"] = ["durable_learning_receipt_not_verified"]
            break

        learning_receipts.append({
            "learning_ref": learning_ref,
            "candidate_ref": candidate_ref,
        })
        baseline = candidate_ref
        stop_reason = "cycle_limit_reached" if iteration == max_cycles else "next_cycle_ready"

    last = history[-1] if history else {}
    passed = bool(history) and last.get("cycle_passed") is True
    return {
        "schema_version": "athena.rsi_lifecycle.v1",
        "status": "PROPOSED_FOR_HUMAN_REVIEW" if passed else "HELD",
        "objective": objective.strip(),
        "completed_cycles": len(history),
        "cycles": history,
        "learning_receipts": learning_receipts,
        "next_cycle_baseline_ref": baseline if passed else None,
        "stop_reason": stop_reason,
        "production_mutation_performed": False,
        "model_weights_mutated": False,
        "policy_mutated": False,
        "permissions_expanded": False,
        "execution_authority": "none",
    }
