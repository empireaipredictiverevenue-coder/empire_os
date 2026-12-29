"""Tests for governed harness contracts and workflow state transitions."""
import pytest
from empire_os.harness import ContractError, WorkflowRun, WorkflowStateError, validate_workflow
from empire_os.harness.runtime import evaluate_metrics, learning_candidate


def sample_workflow():
    return {"id": "test.workflow", "version": "1.0.0", "status": "active",
        "owner_agent": "test-agent", "objective": "Complete a verifiable research task",
        "risk": "low", "inputs": ["question"],
        "steps": [
            {"id": "research", "action": "gather evidence", "side_effect": "read"},
            {"id": "publish", "action": "publish externally", "side_effect": "external",
             "requires_approval": True}],
        "acceptance_criteria": ["Evidence-backed result"],
        "failure_policy": {"retry_limit": 1, "escalate_after": 1}}


def test_workflow_rejects_external_side_effect_without_approval():
    workflow = sample_workflow()
    workflow["steps"][1]["requires_approval"] = False
    with pytest.raises(ContractError):
        validate_workflow(workflow)


def test_workflow_requires_evidence_before_step_completion():
    run = WorkflowRun(sample_workflow(), "run-1")
    run.start()
    run.begin_step()
    with pytest.raises(WorkflowStateError):
        run.complete_step()
    run.complete_step(evidence=[{"ref": "source-1"}])
    assert run.state.value == "running"


def test_external_step_blocks_until_approval():
    run = WorkflowRun(sample_workflow(), "run-2")
    run.start()
    run.begin_step()
    run.complete_step(evidence=[{"ref": "source-1"}])
    assert run.begin_step()["status"] == "approval_required"
    run.approve("publish", "owner", "Approved for test")
    run.begin_step()
    run.complete_step(evidence=[{"ref": "publication-record"}])
    assert run.state.value == "completed"


def test_metric_evaluation_fails_on_missing_or_out_of_range_values():
    result = evaluate_metrics({"accuracy": 0.91, "latency_ms": 900},
        {"accuracy": {"min": 0.9}, "latency_ms": {"max": 500}})
    assert result["passed"] is False
    assert result["checks"]["accuracy"]["passed"] is True
    assert result["checks"]["latency_ms"]["passed"] is False


def test_learning_candidate_is_review_only():
    candidate = learning_candidate("run-3", "workflow", "Step order improved",
        ["eval-12"], "Promote workflow v2")
    assert candidate["status"] == "pending_review"
    assert "owner_approval" in candidate["promotion_requires"]
