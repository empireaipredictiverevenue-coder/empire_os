import pytest
from fastapi import HTTPException

from empire_os.agi_control_api import (
    RSILifecycleRequest,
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
        verify_receipts=lambda cycle: True,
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


def test_rsi_run_endpoint_executes_injected_lifecycle():
    router = create_agi_control_router(rsi_adapters=_adapters())
    endpoint = _endpoint(router, "/v1/agi-control/rsi/run")
    result = endpoint(RSILifecycleRequest(
        objective="Improve task accuracy",
        baseline_ref="artifact:baseline",
        max_cycles=1,
    ))
    assert result["status"] == "PROPOSED_FOR_HUMAN_REVIEW"
    assert result["completed_cycles"] == 1
    assert result["production_mutation_performed"] is False
