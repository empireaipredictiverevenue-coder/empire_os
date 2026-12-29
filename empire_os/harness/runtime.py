"""Deterministic workflow state machine; no tools or persistence are invoked."""
from __future__ import annotations
from copy import deepcopy
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Mapping
from .contracts import validate_workflow


class WorkflowStateError(RuntimeError):
    """Raised for an invalid workflow state transition."""


class RunState(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    WAITING_APPROVAL = "waiting_approval"
    FAILED = "failed"
    COMPLETED = "completed"


class WorkflowRun:
    """In-memory state machine; an owning adapter must provide durable storage."""
    def __init__(self, workflow: Mapping[str, Any], run_id: str,
                 inputs: Mapping[str, Any] | None = None):
        self.workflow = validate_workflow(workflow)
        if not run_id:
            raise ValueError("run_id is required")
        self.run_id = run_id
        self.inputs = dict(inputs or {})
        self.state = RunState.PENDING
        self.step_index = 0
        self.step_states = {step["id"]: "pending" for step in self.workflow["steps"]}
        self.approvals: dict[str, dict[str, Any]] = {}
        self.evidence: dict[str, list[dict[str, Any]]] = {}
        self.outputs: dict[str, dict[str, Any]] = {}
        self.failure: dict[str, Any] | None = None
        self.created_at = self._now()
        self.updated_at = self.created_at

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @property
    def current_step(self) -> dict[str, Any] | None:
        return self.workflow["steps"][self.step_index] if self.step_index < len(self.workflow["steps"]) else None

    def start(self) -> dict[str, Any]:
        if self.state != RunState.PENDING:
            raise WorkflowStateError("only pending runs can be started")
        self.state = RunState.RUNNING
        self.updated_at = self._now()
        return self.snapshot()

    def begin_step(self) -> dict[str, Any]:
        if self.state != RunState.RUNNING:
            raise WorkflowStateError("run must be running to begin a step")
        step = self.current_step
        if step is None:
            raise WorkflowStateError("workflow has no remaining steps")
        if step["side_effect"] in {"external", "destructive"}:
            approval = self.approvals.get(step["id"])
            if not approval or not approval.get("approved"):
                self.state = RunState.WAITING_APPROVAL
                self.updated_at = self._now()
                return {"status": "approval_required", "step_id": step["id"], "run": self.snapshot()}
        self.step_states[step["id"]] = "running"
        self.updated_at = self._now()
        return {"status": "ready", "step": deepcopy(step), "run": self.snapshot()}

    def approve(self, step_id: str, approver: str, reason: str) -> dict[str, Any]:
        step = self.current_step
        if self.state != RunState.WAITING_APPROVAL or step is None or step["id"] != step_id:
            raise WorkflowStateError("approval does not match the blocked step")
        if not approver.strip() or not reason.strip():
            raise ValueError("approver and approval reason are required")
        self.approvals[step_id] = {"approved": True, "approver": approver,
            "reason": reason, "at": self._now()}
        self.state = RunState.RUNNING
        self.updated_at = self._now()
        return self.snapshot()

    def complete_step(self, output: Mapping[str, Any] | None = None,
                      evidence: list[Mapping[str, Any]] | None = None) -> dict[str, Any]:
        if self.state != RunState.RUNNING:
            raise WorkflowStateError("run must be running to complete a step")
        step = self.current_step
        if step is None or self.step_states[step["id"]] != "running":
            raise WorkflowStateError("current step has not been started")
        if output is not None and not isinstance(output, Mapping):
            raise TypeError("output must be a mapping or None")
        proof = [dict(item) for item in (evidence or [])]
        if step.get("evidence_required", True) and not proof:
            raise WorkflowStateError(f"step {step['id']} requires evidence")
        self.evidence[step["id"]] = proof
        self.outputs[step["id"]] = deepcopy(dict(output or {}))
        self.step_states[step["id"]] = "completed"
        self.step_index += 1
        if self.step_index == len(self.workflow["steps"]):
            self.state = RunState.COMPLETED
        self.updated_at = self._now()
        return self.snapshot()

    def fail(self, reason: str, retryable: bool = False) -> dict[str, Any]:
        if self.state not in {RunState.RUNNING, RunState.WAITING_APPROVAL}:
            raise WorkflowStateError("only active runs can fail")
        self.failure = {"reason": reason, "retryable": bool(retryable), "at": self._now()}
        if self.current_step:
            self.step_states[self.current_step["id"]] = "failed"
        self.state = RunState.FAILED
        self.updated_at = self._now()
        return self.snapshot()

    @classmethod
    def from_snapshot(cls, workflow: Mapping[str, Any],
                      snapshot: Mapping[str, Any]) -> "WorkflowRun":
        """Restore a run from a durable-store record after strict contract checks.

        The caller supplies the versioned workflow definition. Persistence remains
        the responsibility of an EmpireDB-backed adapter, not this state machine.
        """
        if not isinstance(snapshot, Mapping):
            raise ValueError("snapshot must be a mapping")
        run = cls(workflow, str(snapshot.get("run_id", "")),
                  snapshot.get("inputs", {}))
        if snapshot.get("workflow_id") != run.workflow["id"]:
            raise ValueError("snapshot workflow_id does not match workflow")
        if snapshot.get("workflow_version") != run.workflow["version"]:
            raise ValueError("snapshot workflow_version does not match workflow")
        try:
            state = RunState(snapshot["state"])
            step_index = snapshot["step_index"]
            step_states = dict(snapshot["step_states"])
            approvals = deepcopy(dict(snapshot.get("approvals", {})))
            evidence = deepcopy(dict(snapshot.get("evidence", {})))
            outputs = deepcopy(dict(snapshot.get("outputs", {})))
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("snapshot is missing valid run state") from exc
        step_ids = {step["id"] for step in run.workflow["steps"]}
        if not isinstance(step_index, int) or isinstance(step_index, bool) or not 0 <= step_index <= len(step_ids):
            raise ValueError("snapshot step_index is outside the workflow")
        if set(step_states) != step_ids or any(
            value not in {"pending", "running", "completed", "failed"}
            for value in step_states.values()
        ):
            raise ValueError("snapshot step_states do not match workflow steps")
        if not set(approvals) <= step_ids or not set(evidence) <= step_ids:
            raise ValueError("snapshot approvals/evidence contain unknown steps")
        completed_steps = {step_id for step_id, value in step_states.items() if value == "completed"}
        if not set(outputs) <= completed_steps or any(not isinstance(value, Mapping) for value in outputs.values()):
            raise ValueError("snapshot outputs must be objects for completed workflow steps")
        if not isinstance(snapshot.get("created_at"), str) or not isinstance(snapshot.get("updated_at"), str):
            raise ValueError("snapshot timestamps are required")
        failure = deepcopy(snapshot.get("failure"))
        if failure is not None and not isinstance(failure, Mapping):
            raise ValueError("snapshot failure must be an object or null")
        run.state = state
        run.step_index = step_index
        run.step_states = step_states
        run.approvals = approvals
        run.evidence = evidence
        run.outputs = outputs
        run.failure = dict(failure) if failure is not None else None
        run.created_at = snapshot["created_at"]
        run.updated_at = snapshot["updated_at"]
        return run

    def snapshot(self) -> dict[str, Any]:
        return {"run_id": self.run_id, "workflow_id": self.workflow["id"],
            "workflow_version": self.workflow["version"], "inputs": deepcopy(self.inputs),
            "state": self.state.value, "step_index": self.step_index, "step_states": deepcopy(self.step_states),
            "approvals": deepcopy(self.approvals), "evidence": deepcopy(self.evidence),
            "outputs": deepcopy(self.outputs), "failure": deepcopy(self.failure), "created_at": self.created_at,
            "updated_at": self.updated_at}


def evaluate_metrics(metrics: Mapping[str, float],
                     thresholds: Mapping[str, Mapping[str, float]]) -> dict[str, Any]:
    """Evaluate numeric metrics against min/max thresholds; missing values fail."""
    checks = {}
    for name, rule in thresholds.items():
        value = metrics.get(name)
        passed = value is not None
        if passed and "min" in rule:
            passed = passed and value >= rule["min"]
        if passed and "max" in rule:
            passed = passed and value <= rule["max"]
        checks[name] = {"value": value, "rule": dict(rule), "passed": bool(passed)}
    return {"passed": bool(checks) and all(item["passed"] for item in checks.values()),
            "checks": checks}


def learning_candidate(source_run_id: str, category: str, observation: str,
                       evidence_refs: list[str], proposed_change: str) -> dict[str, Any]:
    """Create a review-only learning record; never auto-promotes model changes."""
    if not all([source_run_id, category, observation, proposed_change]) or not evidence_refs:
        raise ValueError("learning candidate requires run, category, observation, evidence and change")
    return {"source_run_id": source_run_id, "category": category,
        "observation": observation, "evidence_refs": list(evidence_refs),
        "proposed_change": proposed_change, "status": "pending_review",
        "promotion_requires": ["independent_evaluation", "owner_approval", "versioned_release"]}
