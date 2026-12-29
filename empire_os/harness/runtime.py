"""Deterministic workflow state machine; no tools or persistence are invoked."""
from __future__ import annotations
from copy import deepcopy
from datetime import datetime, timezone
from enum import Enum
import math
from typing import Any, Mapping
from .contracts import validate_workflow

_EPISTEMIC_STATUSES = {"observed", "inferred", "hypothesis", "contradicted"}


def _validate_evidence_fields(item: Mapping[str, Any]) -> None:
    required_text = ("source_ref", "source_type", "authority", "observation")
    if not isinstance(item, Mapping) or any(
        not isinstance(item.get(field), str) or not item[field].strip()
        for field in required_text
    ):
        raise ValueError("evidence requires source_ref, source_type, authority and observation")
    epistemic_status = item.get("epistemic_status")
    if not isinstance(epistemic_status, str) or epistemic_status not in _EPISTEMIC_STATUSES:
        raise ValueError("evidence epistemic_status is invalid")
    confidence = item.get("confidence")
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1 or (isinstance(confidence, float) and not math.isfinite(confidence)):
        raise ValueError("evidence confidence must be a finite number between 0 and 1")
    limitations = item.get("limitations")
    if not isinstance(limitations, list) or any(not isinstance(value, str) or not value.strip() for value in limitations):
        raise ValueError("evidence limitations must be a list of non-empty strings")
    retrieved_at = item.get("retrieved_at")
    if not isinstance(retrieved_at, str) or not retrieved_at.strip():
        raise ValueError("evidence retrieved_at is required")
    try:
        datetime.fromisoformat(retrieved_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("evidence retrieved_at must be an ISO-8601 timestamp") from exc


def _evidence_provenance(run: "WorkflowRun", step_id: str) -> dict[str, str]:
    return {
        "run_id": run.run_id,
        "workflow_id": run.workflow["id"],
        "workflow_version": run.workflow["version"],
        "step_id": step_id,
        "agent_id": run.workflow["owner_agent"],
        "recorded_at": run._now(),
    }


def _validate_stored_evidence(item: Mapping[str, Any], run: "WorkflowRun", step_id: str) -> None:
    _validate_evidence_fields(item)
    provenance = item.get("provenance")
    if not isinstance(provenance, Mapping):
        raise ValueError("stored evidence provenance is required")
    expected = {
        "run_id": run.run_id,
        "workflow_id": run.workflow["id"],
        "workflow_version": run.workflow["version"],
        "step_id": step_id,
        "agent_id": run.workflow["owner_agent"],
    }
    if any(provenance.get(key) != value for key, value in expected.items()):
        raise ValueError("stored evidence provenance does not match its workflow context")
    recorded_at = provenance.get("recorded_at")
    if not isinstance(recorded_at, str):
        raise ValueError("stored evidence recorded_at is required")
    try:
        datetime.fromisoformat(recorded_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("stored evidence recorded_at must be an ISO-8601 timestamp") from exc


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
        if not isinstance(run_id, str) or not run_id.strip():
            raise ValueError("run_id is required")
        if inputs is not None and not isinstance(inputs, Mapping):
            raise TypeError("inputs must be a mapping or None")
        self.run_id = run_id.strip()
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

    def _require_active_workflow(self) -> None:
        if self.workflow.get("status") != "active":
            raise WorkflowStateError("workflow must be active to execute")

    @property
    def current_step(self) -> dict[str, Any] | None:
        return self.workflow["steps"][self.step_index] if self.step_index < len(self.workflow["steps"]) else None

    def start(self) -> dict[str, Any]:
        if self.state != RunState.PENDING:
            raise WorkflowStateError("only pending runs can be started")
        self._require_active_workflow()
        self.state = RunState.RUNNING
        self.updated_at = self._now()
        return self.snapshot()

    def begin_step(self) -> dict[str, Any]:
        if self.state != RunState.RUNNING:
            raise WorkflowStateError("run must be running to begin a step")
        self._require_active_workflow()
        step = self.current_step
        if step is None:
            raise WorkflowStateError("workflow has no remaining steps")
        if self.step_states[step["id"]] == "running":
            raise WorkflowStateError("current step is already running")
        if step.get("requires_approval", False):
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
        self._require_active_workflow()
        if not isinstance(approver, str) or not approver.strip() or not isinstance(reason, str) or not reason.strip():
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
        self._require_active_workflow()
        step = self.current_step
        if step is None or self.step_states[step["id"]] != "running":
            raise WorkflowStateError("current step has not been started")
        if output is not None and not isinstance(output, Mapping):
            raise TypeError("output must be a mapping or None")
        proof = []
        for item in evidence or []:
            if not isinstance(item, Mapping):
                raise TypeError("each evidence item must be a mapping")
            record = dict(item)
            _validate_evidence_fields(record)
            record["provenance"] = _evidence_provenance(self, step["id"])
            proof.append(record)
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
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("failure reason is required")
        if not isinstance(retryable, bool):
            raise TypeError("retryable must be a boolean")
        self.failure = {"reason": reason.strip(), "retryable": retryable, "at": self._now()}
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
        snapshot_run_id = snapshot.get("run_id")
        if not isinstance(snapshot_run_id, str) or not snapshot_run_id.strip():
            raise ValueError("snapshot run_id is required")
        run = cls(workflow, snapshot_run_id, snapshot.get("inputs", {}))
        if snapshot.get("workflow_id") != run.workflow["id"]:
            raise ValueError("snapshot workflow_id does not match workflow")
        if snapshot.get("workflow_version") != run.workflow["version"]:
            raise ValueError("snapshot workflow_version does not match workflow")
        for field in ("step_states", "approvals", "evidence", "outputs"):
            if not isinstance(snapshot.get(field, {}), Mapping):
                raise ValueError(f"snapshot {field} must be an object")
        try:
            state = RunState(snapshot["state"])
            step_index = snapshot["step_index"]
            step_states = dict(snapshot["step_states"])
            approvals = deepcopy(dict(snapshot.get("approvals", {})))
            evidence = deepcopy(dict(snapshot.get("evidence", {})))
            outputs = deepcopy(dict(snapshot.get("outputs", {})))
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("snapshot is missing valid run state") from exc
        steps = run.workflow["steps"]
        step_ids = {step["id"] for step in steps}
        if not isinstance(step_index, int) or isinstance(step_index, bool) or not 0 <= step_index <= len(steps):
            raise ValueError("snapshot step_index is outside the workflow")
        if not isinstance(step_states, dict) or set(step_states) != step_ids or any(
            not isinstance(value, str) or value not in {"pending", "running", "completed", "failed"}
            for value in step_states.values()
        ):
            raise ValueError("snapshot step_states do not match workflow steps")
        if any(step_states[steps[index]["id"]] != "completed" for index in range(step_index)):
            raise ValueError("snapshot completed-step prefix is inconsistent with step_index")
        if any(step_states[steps[index]["id"]] != "pending" for index in range(step_index + 1, len(steps))):
            raise ValueError("snapshot contains progressed steps beyond step_index")
        if step_index < len(steps) and step_states[steps[step_index]["id"]] not in {"pending", "running", "failed"}:
            raise ValueError("snapshot current step has an invalid state")
        if not isinstance(approvals, dict) or not set(approvals) <= step_ids:
            raise ValueError("snapshot approvals contain unknown steps")
        for step_id, approval in approvals.items():
            step = next(item for item in steps if item["id"] == step_id)
            if steps.index(step) > step_index:
                raise ValueError("snapshot contains approval for a future step")
            if not step.get("requires_approval", False):
                raise ValueError("snapshot approval exists for a step without an approval gate")
            if not isinstance(approval, Mapping) or approval.get("approved") is not True or any(
                not isinstance(approval.get(field), str) or not approval[field].strip()
                for field in ("approver", "reason", "at")
            ):
                raise ValueError("snapshot approval record is invalid")
            try:
                datetime.fromisoformat(approval["at"].replace("Z", "+00:00"))
            except ValueError as exc:
                raise ValueError("snapshot approval timestamp must be ISO-8601") from exc
        if not isinstance(evidence, dict) or not set(evidence) <= step_ids:
            raise ValueError("snapshot evidence contains unknown steps")
        completed_steps = {step_id for step_id, value in step_states.items() if value == "completed"}
        if set(evidence) != completed_steps or any(
            not isinstance(items, list) or any(not isinstance(item, Mapping) for item in items)
            for items in evidence.values()
        ):
            raise ValueError("snapshot evidence must exist only for completed steps as lists of objects")
        for step_id, items in evidence.items():
            step = next(item for item in steps if item["id"] == step_id)
            if step.get("evidence_required", True) and not items:
                raise ValueError("completed step is missing required evidence")
            for evidence_item in items:
                _validate_stored_evidence(evidence_item, run, step_id)
        if not isinstance(outputs, dict) or set(outputs) != completed_steps or any(
            not isinstance(value, Mapping) for value in outputs.values()
        ):
            raise ValueError("snapshot outputs must exist for every completed workflow step")
        if not isinstance(snapshot.get("inputs"), Mapping):
            raise ValueError("snapshot inputs must be an object")
        for field in ("created_at", "updated_at"):
            value = snapshot.get(field)
            if not isinstance(value, str):
                raise ValueError("snapshot timestamps are required")
            try:
                datetime.fromisoformat(value.replace("Z", "+00:00"))
            except ValueError as exc:
                raise ValueError(f"snapshot {field} must be an ISO-8601 timestamp") from exc
        failure = deepcopy(snapshot.get("failure"))
        if failure is not None and (not isinstance(failure, Mapping) or any(
            not isinstance(failure.get(field), str) or not failure[field].strip()
            for field in ("reason", "at")
        ) or not isinstance(failure.get("retryable"), bool)):
            raise ValueError("snapshot failure record is invalid")
        if failure is not None:
            try:
                datetime.fromisoformat(failure["at"].replace("Z", "+00:00"))
            except ValueError as exc:
                raise ValueError("snapshot failure timestamp must be ISO-8601") from exc
        if state == RunState.COMPLETED and (step_index != len(steps) or any(value != "completed" for value in step_states.values())):
            raise ValueError("completed snapshot must contain only completed steps")
        if state == RunState.PENDING and (step_index != 0 or any(value != "pending" for value in step_states.values())):
            raise ValueError("pending snapshot cannot contain progressed steps")
        if state == RunState.WAITING_APPROVAL:
            current = steps[step_index] if step_index < len(steps) else None
            if current is None or not current.get("requires_approval", False) or step_states[current["id"]] != "pending" or current["id"] in approvals:
                raise ValueError("waiting-approval snapshot does not match a blocked approval step")
        if state == RunState.FAILED:
            current = steps[step_index] if step_index < len(steps) else None
            if failure is None or current is None or step_states[current["id"]] != "failed":
                raise ValueError("failed snapshot must identify its failed current step")
        elif failure is not None:
            raise ValueError("only failed snapshots may contain failure details")
        if state == RunState.RUNNING and (step_index >= len(steps) or step_states[steps[step_index]["id"]] not in {"pending", "running"}):
            raise ValueError("running snapshot has no runnable current step")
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
