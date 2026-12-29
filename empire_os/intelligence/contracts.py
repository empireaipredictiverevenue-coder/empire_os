"""Dependency-light contracts for vertical harnesses and agent workflows.

These validate configuration artefacts only. They do not execute agents,
grant permissions, call tools, or imply deployment.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


class ContractValidationError(ValueError):
    """Raised when a harness or workflow contract is incomplete or invalid."""


def _text(data: dict[str, Any], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ContractValidationError(f"{key} must be a non-empty string")
    return value.strip()


def _strings(data: dict[str, Any], key: str, required: bool = False) -> tuple[str, ...]:
    value = data.get(key, [])
    if not isinstance(value, list) or any(not isinstance(v, str) or not v.strip() for v in value):
        raise ContractValidationError(f"{key} must be a list of non-empty strings")
    result = tuple(v.strip() for v in value)
    if required and not result:
        raise ContractValidationError(f"{key} must contain at least one item")
    if len(result) != len(set(result)):
        raise ContractValidationError(f"{key} must not contain duplicates")
    return result


@dataclass(frozen=True)
class HarnessSpec:
    id: str
    version: str
    title: str
    domain: str
    owner: str
    status: str
    scope: str
    methods: tuple[str, ...]
    workflow_refs: tuple[str, ...]
    evaluation_metrics: tuple[str, ...]
    approval_gates: tuple[str, ...]

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "HarnessSpec":
        if not isinstance(data, dict):
            raise ContractValidationError("harness must be an object")
        status = _text(data, "status")
        if status not in {"draft", "validated", "approved", "active", "deprecated"}:
            raise ContractValidationError(f"unsupported harness status: {status}")
        return cls(
            id=_text(data, "id"), version=_text(data, "version"),
            title=_text(data, "title"), domain=_text(data, "domain"),
            owner=_text(data, "owner"), status=status, scope=_text(data, "scope"),
            methods=_strings(data, "methods", required=True),
            workflow_refs=_strings(data, "workflow_refs"),
            evaluation_metrics=_strings(data, "evaluation_metrics", required=True),
            approval_gates=_strings(data, "approval_gates"),
        )


@dataclass(frozen=True)
class WorkflowStep:
    id: str
    action: str
    success_criteria: str
    on_failure: str
    next_step: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "WorkflowStep":
        if not isinstance(data, dict):
            raise ContractValidationError("workflow step must be an object")
        policy = _text(data, "on_failure")
        if policy not in {"retry", "escalate", "stop", "compensate"}:
            raise ContractValidationError(f"unsupported failure policy: {policy}")
        next_step = data.get("next_step")
        if next_step is not None and (not isinstance(next_step, str) or not next_step.strip()):
            raise ContractValidationError("next_step must be null or non-empty")
        return cls(
            id=_text(data, "id"), action=_text(data, "action"),
            success_criteria=_text(data, "success_criteria"),
            on_failure=policy, next_step=next_step.strip() if next_step else None,
        )


@dataclass(frozen=True)
class WorkflowSpec:
    id: str
    version: str
    title: str
    objective: str
    owner_agent_ids: tuple[str, ...]
    harness_refs: tuple[str, ...]
    trigger: str
    steps: tuple[WorkflowStep, ...]
    output_contract: str
    evaluation_metrics: tuple[str, ...]
    human_approval_required: bool

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "WorkflowSpec":
        if not isinstance(data, dict):
            raise ContractValidationError("workflow must be an object")
        raw_steps = data.get("steps")
        if not isinstance(raw_steps, list) or not raw_steps:
            raise ContractValidationError("steps must be a non-empty list")
        steps = tuple(WorkflowStep.from_dict(item) for item in raw_steps)
        step_ids = [step.id for step in steps]
        if len(step_ids) != len(set(step_ids)):
            raise ContractValidationError("workflow step IDs must be unique")
        known = set(step_ids)
        for step in steps:
            if step.next_step is not None and step.next_step not in known:
                raise ContractValidationError(f"unknown next_step: {step.next_step}")
        approval = data.get("human_approval_required", True)
        if not isinstance(approval, bool):
            raise ContractValidationError("human_approval_required must be boolean")
        return cls(
            id=_text(data, "id"), version=_text(data, "version"),
            title=_text(data, "title"), objective=_text(data, "objective"),
            owner_agent_ids=_strings(data, "owner_agent_ids", required=True),
            harness_refs=_strings(data, "harness_refs", required=True),
            trigger=_text(data, "trigger"), steps=steps,
            output_contract=_text(data, "output_contract"),
            evaluation_metrics=_strings(data, "evaluation_metrics", required=True),
            human_approval_required=approval,
        )


def _load(path: str | Path) -> dict[str, Any]:
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ContractValidationError(f"cannot load catalog {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ContractValidationError("catalog root must be an object")
    return value


def load_harness_catalog(path: str | Path) -> tuple[HarnessSpec, ...]:
    raw = _load(path).get("harnesses")
    if not isinstance(raw, list):
        raise ContractValidationError("harnesses must be a list")
    items = tuple(HarnessSpec.from_dict(item) for item in raw)
    ids = [item.id for item in items]
    if len(ids) != len(set(ids)):
        raise ContractValidationError("harness IDs must be unique")
    return items


def load_workflow_catalog(path: str | Path) -> tuple[WorkflowSpec, ...]:
    raw = _load(path).get("workflows")
    if not isinstance(raw, list):
        raise ContractValidationError("workflows must be a list")
    items = tuple(WorkflowSpec.from_dict(item) for item in raw)
    ids = [item.id for item in items]
    if len(ids) != len(set(ids)):
        raise ContractValidationError("workflow IDs must be unique")
    return items


def validate_catalogs(harnesses: Iterable[HarnessSpec], workflows: Iterable[WorkflowSpec]) -> None:
    harness_items, workflow_items = tuple(harnesses), tuple(workflows)
    harness_map = {item.id: item for item in harness_items}
    workflow_map = {item.id: item for item in workflow_items}
    if len(harness_map) != len(harness_items) or len(workflow_map) != len(workflow_items):
        raise ContractValidationError("catalog IDs must be unique")
    for harness in harness_items:
        missing = set(harness.workflow_refs) - set(workflow_map)
        if missing:
            raise ContractValidationError(f"harness {harness.id} references unknown workflows: {sorted(missing)}")
    for workflow in workflow_items:
        missing = set(workflow.harness_refs) - set(harness_map)
        if missing:
            raise ContractValidationError(f"workflow {workflow.id} references unknown harnesses: {sorted(missing)}")
