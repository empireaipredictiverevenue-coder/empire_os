"""Read-only ATHENA bridge for canonical AgentOS completed-work evidence.

Reads the existing DepartmentWorkQueue DONE record. It does not create a queue,
execute work, authenticate a worker, approve a mutation, or promote a proposal.
"""
from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any


_SHA1 = re.compile(r"^[0-9a-f]{40}$")
_SAFE_BRANCH = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,199}$")


class AgentOSWorkEvidenceError(ValueError):
    """Canonical AgentOS work evidence is absent, mismatched, or incomplete."""


def _mapping(value: Any, name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise AgentOSWorkEvidenceError(f"{name}_invalid")
    return value


def _text(value: Any, name: str, limit: int = 256) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise AgentOSWorkEvidenceError(f"{name}_required")
    return value.strip()


def _items(value: Any, name: str) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)) or not value:
        raise AgentOSWorkEvidenceError(f"{name}_required")
    result = tuple(_text(item, name, 512) for item in value)
    if len(set(result)) != len(result):
        raise AgentOSWorkEvidenceError(f"{name}_duplicate")
    return result


def _branch(value: Any, name: str) -> str:
    result = _text(value, name, 200)
    if (
        not _SAFE_BRANCH.fullmatch(result)
        or result.startswith("/")
        or result.endswith("/")
        or "//" in result
        or ".." in result
    ):
        raise AgentOSWorkEvidenceError(f"{name}_invalid")
    return result


def _scope(value: str) -> str:
    result = value.replace("\\", "/")
    if (
        not result
        or result.startswith("/")
        or result.endswith("/")
        or any(part in {"", ".", ".."} for part in result.split("/"))
    ):
        raise AgentOSWorkEvidenceError("expected_allowed_path_invalid")
    return result


def _inside_scope(path: str, scopes: Sequence[str]) -> bool:
    clean = path.replace("\\", "/")
    if (
        not clean
        or clean.startswith("/")
        or clean.endswith("/")
        or any(part in {"", ".", ".."} for part in clean.split("/"))
    ):
        return False
    return any(clean == scope or clean.startswith(scope + "/") for scope in scopes)


def read_agentos_completed_work_evidence(
    repo_root: str | Path,
    *,
    work_id: str,
    expected_tenant_id: str,
    expected_proposal_branch: str,
    expected_base_branch: str,
    expected_allowed_paths: Sequence[str],
    expected_required_tests: Sequence[str],
    reader: Callable[[str | Path, str], Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Read back one exact AgentOS candidate-gate record; never authorise it.

    Production callers omit reader, using DepartmentWorkQueue's canonical
    read-only API. Worker identity, WARDEN approval, founder release and
    production promotion are never inferred from DONE status or test results.
    """
    clean_id = _text(work_id, "work_id", 128)
    tenant = _text(expected_tenant_id, "expected_tenant_id")
    proposal_branch = _branch(expected_proposal_branch, "expected_proposal_branch")
    base_branch = _branch(expected_base_branch, "expected_base_branch")
    allowed = tuple(_scope(x) for x in _items(list(expected_allowed_paths), "expected_allowed_paths"))
    tests = _items(list(expected_required_tests), "expected_required_tests")

    if reader is None:
        from empire_os.department_work_queue import DepartmentWorkQueue
        reader = DepartmentWorkQueue.read_completed_work

    try:
        work = _mapping(reader(repo_root, clean_id), "completed_work")
    except AgentOSWorkEvidenceError:
        raise
    except Exception as exc:
        raise AgentOSWorkEvidenceError("canonical_completed_work_unavailable") from exc

    if work.get("id") != clean_id or work.get("status") != "DONE":
        raise AgentOSWorkEvidenceError("canonical_done_work_required")
    if work.get("tenant_id") != tenant:
        raise AgentOSWorkEvidenceError("tenant_binding_mismatch")
    if work.get("target_component") != "agent_tool_execution_plane":
        raise AgentOSWorkEvidenceError("agent_tool_execution_plane_work_required")

    intelligence = _mapping(work.get("intelligence_request"), "intelligence_request")
    contract = _mapping(intelligence.get("execution_plane"), "execution_plane_contract")
    if _items(contract.get("allowed_paths"), "declared_allowed_paths") != allowed:
        raise AgentOSWorkEvidenceError("allowed_paths_binding_mismatch")
    if _items(contract.get("required_tests"), "declared_required_tests") != tests:
        raise AgentOSWorkEvidenceError("required_tests_request_binding_mismatch")
    declared_base = str(contract.get("base_branch") or "").strip()
    if declared_base and declared_base != base_branch:
        raise AgentOSWorkEvidenceError("base_branch_request_binding_mismatch")

    result = _mapping(work.get("result"), "work_result")
    if result.get("adapter") != "agent_tool_execution_plane":
        raise AgentOSWorkEvidenceError("agent_tool_execution_plane_result_required")
    if result.get("execution_authority") != "none":
        raise AgentOSWorkEvidenceError("unexpected_work_execution_authority")
    if result.get("external_execution_performed") is not False:
        raise AgentOSWorkEvidenceError("external_execution_must_be_false")

    dispatch = _mapping(result.get("dispatch"), "dispatch_result")
    if dispatch.get("status") != "CANDIDATE_GATE_PASSED":
        raise AgentOSWorkEvidenceError("dispatch_candidate_status_not_passed")
    if dispatch.get("execution_authority") != "none":
        raise AgentOSWorkEvidenceError("dispatch_authority_must_be_none")
    for key in ("external_send", "payment_action", "revenue_recognition", "production_deploy"):
        if dispatch.get(key) is not False:
            raise AgentOSWorkEvidenceError(f"{key}_must_be_false")

    plan = _mapping(dispatch.get("verification_plan"), "verification_plan")
    if _items(plan.get("pytest_targets"), "verification_tests") != tests:
        raise AgentOSWorkEvidenceError("required_tests_binding_mismatch")

    worker_result = _mapping(dispatch.get("worker_result"), "worker_result")
    if _branch(worker_result.get("proposal_branch"), "proposal_branch") != proposal_branch:
        raise AgentOSWorkEvidenceError("proposal_branch_binding_mismatch")

    gate = _mapping(dispatch.get("proposal_gate"), "proposal_gate")
    if (
        gate.get("proposal_branch") != proposal_branch
        or gate.get("candidate_gate_passed") is not True
        or gate.get("awaiting_promptfoo") is True
    ):
        raise AgentOSWorkEvidenceError("candidate_gate_not_passed")

    candidate = _mapping(gate.get("candidate_verification"), "candidate_verification")
    if candidate.get("proposal_branch") != proposal_branch:
        raise AgentOSWorkEvidenceError("candidate_branch_mismatch")
    if candidate.get("base_branch") != base_branch:
        raise AgentOSWorkEvidenceError("candidate_base_branch_mismatch")
    if candidate.get("passed") is not True:
        raise AgentOSWorkEvidenceError("candidate_verification_not_passed")
    for key in ("production_mutation", "production_merge", "production_deploy"):
        if candidate.get(key) is not False:
            raise AgentOSWorkEvidenceError(f"candidate_{key}_must_be_false")
    if candidate.get("execution_authority") != "none":
        raise AgentOSWorkEvidenceError("candidate_execution_authority_must_be_none")

    commit = _text(candidate.get("proposal_commit"), "proposal_commit", 40)
    if not _SHA1.fullmatch(commit):
        raise AgentOSWorkEvidenceError("proposal_commit_invalid")
    changed = _items(candidate.get("changed_paths"), "changed_paths")
    if any(not _inside_scope(path, allowed) for path in changed):
        raise AgentOSWorkEvidenceError("candidate_changed_path_outside_scope")
    rejected = candidate.get("rejected_paths")
    if not isinstance(rejected, list) or rejected:
        raise AgentOSWorkEvidenceError("candidate_rejected_paths_present")

    checks = candidate.get("checks")
    if not isinstance(checks, list):
        raise AgentOSWorkEvidenceError("candidate_checks_invalid")
    pytest_checks = [
        row for row in checks
        if isinstance(row, Mapping) and row.get("kind") == "pytest"
    ]
    if len(pytest_checks) != 1:
        raise AgentOSWorkEvidenceError("single_pytest_check_required")
    check = pytest_checks[0]
    if _items(check.get("targets"), "pytest_check_targets") != tests or check.get("returncode") != 0:
        raise AgentOSWorkEvidenceError("required_pytest_check_not_passed")

    refs = work.get("result_evidence_refs")
    if not isinstance(refs, list):
        raise AgentOSWorkEvidenceError("result_evidence_refs_invalid")
    evidence_refs = list(dict.fromkeys(_text(ref, "result_evidence_ref", 2048) for ref in refs))

    return {
        "schema_version": "empire.athena.agentos_candidate_evidence.v1",
        "status": "UNAUTHENTICATED_CANDIDATE_READBACK",
        "source_owner": "AgentOS.DepartmentWorkQueue",
        "source_work_id": clean_id,
        "tenant_id": tenant,
        "plan_id": _text(work.get("plan_id"), "plan_id"),
        "step_id": _text(work.get("step_id"), "step_id"),
        "target_component": "agent_tool_execution_plane",
        "action": _text(work.get("action"), "action"),
        "candidate": {
            "proposal_branch": proposal_branch,
            "base_branch": base_branch,
            "proposal_commit": commit,
            "changed_paths": list(changed),
            "allowed_paths": list(allowed),
            "required_tests": list(tests),
            "candidate_gate_reported_passed": True,
        },
        "evidence_refs": evidence_refs,
        "trust": {
            "queue_done_record_read": True,
            "candidate_gate_reported_passed": True,
            "candidate_gate_authenticity_verified": False,
            "worker_identity_verified": False,
            "warden_authorization_verified": False,
            "founder_release_verified": False,
            "production_promotion_allowed": False,
            "learning_acceptance_allowed": False,
        },
        "production_execution_performed": False,
        "external_execution_performed": False,
        "execution_authority": "none",
    }
