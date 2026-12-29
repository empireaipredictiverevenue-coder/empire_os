"""Validation for vertical-harness and agent-workflow JSON contracts."""
from __future__ import annotations
from typing import Any, Mapping


class ContractError(ValueError):
    """Raised when a harness or workflow contract is incomplete or unsafe."""


_ALLOWED_RISK = {"low", "medium", "high", "critical"}
_ALLOWED_EFFECTS = {"read", "compute", "write", "external", "destructive"}


def _required(data: Mapping[str, Any], fields: tuple[str, ...], label: str) -> None:
    missing = [field for field in fields if field not in data or data[field] in (None, "")]
    if missing:
        raise ContractError(f"{label} missing required fields: {', '.join(missing)}")


def _unique_ids(items: list[dict[str, Any]], label: str) -> None:
    ids = [item.get("id") for item in items]
    if any(not value for value in ids):
        raise ContractError(f"{label} entries must all have an id")
    if len(ids) != len(set(ids)):
        raise ContractError(f"{label} ids must be unique")


def validate_harness(harness: Mapping[str, Any]) -> dict[str, Any]:
    """Validate a vertical harness descriptor and return a plain dict."""
    _required(harness, ("id", "version", "status", "domain", "owner",
        "knowledge_sources", "ontology", "methods", "tools", "workflow_refs",
        "evaluation", "governance", "output_contract"), "harness")
    if harness["status"] not in {"proposed", "implemented", "verified", "retired"}:
        raise ContractError("invalid harness.status")
    if not isinstance(harness["knowledge_sources"], list) or not harness["knowledge_sources"]:
        raise ContractError("harness.knowledge_sources must be a non-empty list")
    if not isinstance(harness["ontology"], list) or not harness["ontology"]:
        raise ContractError("harness.ontology must be a non-empty list")
    if not isinstance(harness["methods"], list) or not harness["methods"]:
        raise ContractError("harness.methods must be a non-empty list")
    if not isinstance(harness["output_contract"], list) or not harness["output_contract"]:
        raise ContractError("harness.output_contract must be a non-empty list")
    if not isinstance(harness["tools"], list):
        raise ContractError("harness.tools must be a list")
    if not isinstance(harness["workflow_refs"], list) or not harness["workflow_refs"]:
        raise ContractError("harness.workflow_refs must be a non-empty list")
    if not isinstance(harness["evaluation"], Mapping) or not harness["evaluation"].get("metrics"):
        raise ContractError("harness.evaluation.metrics must be a non-empty list")
    governance = harness["governance"]
    if not isinstance(governance, Mapping):
        raise ContractError("harness.governance must be an object")
    _required(governance, ("approval_required_for", "tenant_isolation", "data_policy"),
              "harness.governance")
    if not isinstance(governance["approval_required_for"], list):
        raise ContractError("governance.approval_required_for must be a list")
    return dict(harness)


def validate_workflow(workflow: Mapping[str, Any]) -> dict[str, Any]:
    """Validate a workflow definition, including mandatory side-effect gates."""
    _required(workflow, ("id", "version", "status", "owner_agent", "objective",
        "risk", "inputs", "steps", "acceptance_criteria", "failure_policy"), "workflow")
    if workflow["status"] not in {"proposed", "active", "verified", "retired"}:
        raise ContractError("invalid workflow.status")
    if workflow["risk"] not in _ALLOWED_RISK:
        raise ContractError(f"workflow.risk must be one of {sorted(_ALLOWED_RISK)}")
    steps = workflow["steps"]
    if not isinstance(steps, list) or not steps:
        raise ContractError("workflow.steps must be a non-empty list")
    _unique_ids(steps, "workflow.steps")
    for step in steps:
        _required(step, ("id", "action", "side_effect"), f"step {step.get('id', '<unknown>')}")
        if step["side_effect"] not in _ALLOWED_EFFECTS:
            raise ContractError(f"step {step['id']} has invalid side_effect")
        if "requires_approval" in step and not isinstance(step["requires_approval"], bool):
            raise ContractError(f"step {step['id']} requires_approval must be boolean")
        if step["side_effect"] in {"external", "destructive"} and step.get("requires_approval") is not True:
            raise ContractError(f"step {step['id']} must require approval")
        if step.get("evidence_required", True) not in (True, False):
            raise ContractError(f"step {step['id']} evidence_required must be boolean")
    if not isinstance(workflow["acceptance_criteria"], list) or not workflow["acceptance_criteria"]:
        raise ContractError("workflow.acceptance_criteria must be a non-empty list")
    return dict(workflow)


def validate_agent_workflow_map(mapping: Mapping[str, Any], known_agents: set[str]) -> dict[str, Any]:
    """Ensure every declared assignment targets a known registry agent."""
    _required(mapping, ("version", "assignments"), "agent_workflow_map")
    assignments = mapping["assignments"]
    if not isinstance(assignments, Mapping):
        raise ContractError("agent_workflow_map.assignments must be an object")
    unknown = sorted(set(assignments) - known_agents)
    if unknown:
        raise ContractError(f"workflow map contains unknown agents: {', '.join(unknown)}")
    for agent_id, assignment in assignments.items():
        _required(assignment, ("primary_workflow", "harnesses", "review_status"),
                  f"assignment {agent_id}")
        if assignment["review_status"] not in {"provisional", "reviewed", "verified"}:
            raise ContractError(f"assignment {agent_id} has invalid review_status")
    return dict(mapping)
