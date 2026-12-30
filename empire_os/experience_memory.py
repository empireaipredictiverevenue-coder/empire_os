"""Governed verified-experience lifecycle for ATHENA.

This module turns a completed, independently verified cognitive run outcome
into an auditable experience record that can be retrieved by later cognitive
runs through the existing ``memory_retrieval`` owner boundary.

It does **not** create a new memory platform or database. Records are stored as
immutable, digest-bound JSON files in the local runtime ledger
``runtime/athena/verified_experience`` using the same atomic publication
contract as the cognitive-run checkpoint adapter. External canonical memory
owners (MEMOS, G-Brain, EmpireDB, OLATH) remain unconnected and are never
represented as integrated.

Promotion rules:

- Acceptance context (verifier, environment and clock) is resolved only from the
  trusted authority boundary in ``athena_acceptance_authority``; callers cannot
  supply a verifier, test environment or checkpoint binding. Test-only accepted
  records are excluded from production retrieval by default.
- A candidate is always evaluated deterministically and every outcome (accepted,
  rejected, contradicted, incomplete) is auditable.
- Only an existing-owner verification decision (owner-collected independent
  evidence recorded by ``cognitive_decision.evaluate_plan_decision``) can
  promote a record to ``ACCEPTED`` for learning-corpus retrieval.
- Caller-supplied or missing verification evidence is rejected. Synthetic
  experience is rejected. Model confidence is retained as uncalibrated metadata
  and is never treated as truth.
- Acceptance is for read-only learning use only. It never grants execution
  approval or execution authority; existing Founder/WARDEN approval gates stay
  pending exactly as recorded by the decision owner.
- Rejected and incomplete records stay excluded. Conflicting accepted outcomes
  in the same scope place the group on contradiction hold instead of silently
  selecting one outcome. Supersession is explicit and cannot revive rejected or
  contradicted records.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from typing import Any, Mapping, Sequence

from empire_os.athena_acceptance_authority import resolve_acceptance_context
from empire_os.cognitive_run_store import FileCognitiveRunStore, write_immutable_json

_resolve_acceptance_context = resolve_acceptance_context

SCHEMA_VERSION = "athena.experience_record.v1"
LEDGER_SCHEMA_VERSION = "athena.experience_ledger.v1"
ACCEPTANCE_RECEIPT_SCHEMA = "athena.authoritative_acceptance_receipt.v1"
LEDGER_SOURCE = "runtime/athena/verified_experience"
EXPERIENCE_STATES = (
    "PROPOSED_HYPOTHESIS",
    "MODEL_ASSESSED",
    "OWNER_REVIEWED_EVIDENCE",
    "INDEPENDENTLY_VERIFIED",
    "VERIFIED_PENDING_ACCEPTANCE",
    "ACCEPTED",
    "REJECTED",
    "CONTRADICTED",
    "INCOMPLETE",
)
OUTCOME_STATUSES = ("VERIFIED_SUCCESS", "VERIFIED_FAILURE", "VERIFIED_PARTIAL")
EXPERIENCE_ID_PATTERN = "exp_"
MAX_LESSON_LENGTH = 4000
MAX_OBJECTIVE_LENGTH = 1000
MAX_LIST_ITEMS = 100
MAX_EXPERIENCE_BYTES = 512 * 1024
MAX_EXPERIENCE_FILES = 2000
ENGINE_SCHEMA_VERSION = "athena.cognitive_run.v1"


def _digest(payload: Any) -> str:
    raw = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return sha256(raw).hexdigest()


def _text(
    value: Any,
    field: str,
    *,
    required: bool = True,
    max_length: int = 512,
) -> str:
    if value is None:
        if not required:
            return ""
        raise ValueError(f"{field}_required")
    if not isinstance(value, str):
        raise ValueError(f"{field}_invalid")
    cleaned = value.strip()
    if required and not cleaned:
        raise ValueError(f"{field}_required")
    if len(cleaned) > max_length:
        raise ValueError(f"{field}_too_long")
    return cleaned


def _string_list(value: Any, field: str) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise ValueError(f"{field}_must_be_a_sequence")
    if len(value) > MAX_LIST_ITEMS:
        raise ValueError(f"{field}_limit_exceeded")
    cleaned: list[str] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, str):
            raise ValueError(f"{field}_entries_must_be_strings")
        text = item.strip()
        if not text or text in seen:
            continue
        if len(text) > 512:
            raise ValueError(f"{field}_value_too_long")
        seen.add(text)
        cleaned.append(text)
    return cleaned


def _now(value: str | None) -> str:
    if value is None:
        return datetime.now(timezone.utc).isoformat()
    if not isinstance(value, str) or not value.strip():
        raise ValueError("recorded_at_required")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("recorded_at_invalid") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("recorded_at_must_be_timezone_aware")
    return parsed.astimezone(timezone.utc).isoformat()


def _after(left: str, right: str) -> bool:
    return datetime.fromisoformat(left.replace("Z", "+00:00")) > datetime.fromisoformat(
        right.replace("Z", "+00:00")
    )


def _root(repo_root: str | Path | None, ledger_root: str | Path | None) -> Path:
    if ledger_root is not None:
        return Path(ledger_root)
    base = (
        Path(repo_root).resolve()
        if repo_root is not None
        else Path(__file__).resolve().parent.parent
    )
    return base / "runtime" / "athena" / "verified_experience"


def _tenant_dir(root: Path, tenant_id: str) -> Path:
    token = sha256(tenant_id.encode("utf-8")).hexdigest()[:24]
    return root / f"tenant_{token}"


def _scope_key(tenant_id: str, task_id: str, plan_digest: str | None) -> str | None:
    if not plan_digest:
        return None
    return _digest({
        "tenant_id": tenant_id,
        "task_id": task_id,
        "plan_digest": plan_digest,
    })[:24]


def _content_digest(row: Mapping[str, Any]) -> str:
    return _digest({
        "outcome_status": row.get("outcome_status"),
        "outcome_ref": row.get("outcome_ref"),
        "lesson": row.get("lesson"),
    })


def _content_from_candidate(candidate: Mapping[str, Any]) -> str:
    return _digest({
        "outcome_status": candidate.get("outcome_status"),
        "outcome_ref": candidate.get("outcome_ref"),
        "lesson": candidate.get("lesson"),
    })


def acceptance_binding_digest(
    *,
    tenant_id: str,
    task_id: str,
    plan_digest: str | None,
    outcome_ref: str,
    outcome_status: str,
    decision: Mapping[str, Any] | None,
    cognitive_run_id: str | None = None,
    checkpoint_version: int | None = None,
    checkpoint_digest: str | None = None,
) -> str:
    """Digest bound by an authoritative acceptance receipt."""
    return _digest({
        "tenant_id": tenant_id,
        "task_id": task_id,
        "plan_digest": plan_digest,
        "outcome_ref": outcome_ref,
        "outcome_status": outcome_status,
        "decision_digest": (
            _digest(decision) if isinstance(decision, Mapping) else None
        ),
        "cognitive_run_id": cognitive_run_id,
        "checkpoint_version": checkpoint_version,
        "checkpoint_digest": checkpoint_digest,
    })


def _acceptance_check(
    decision: Any,
    *,
    plan_digest: str | None,
) -> dict[str, Any]:
    """Validate the existing-owner verification decision without inventing truth."""
    blockers: list[str] = []
    evidence_refs: list[str] = []
    owner_collected = 0
    source = None
    decision_state = None
    independent_status = None
    collection: Mapping[str, Any] = {}
    independent: Mapping[str, Any] = {}
    if not isinstance(decision, Mapping):
        return {
            "accepted": False,
            "rejected": True,
            "blockers": ["unverified_evidence_cannot_enter_trusted_experience"],
            "evidence_refs": [],
            "owner_collected_count": 0,
            "decision_state": None,
            "verification_evidence_source": None,
            "independent_status": None,
            "decision_digest": None,
        }
    decision_state = decision.get("decision_state")
    source = decision.get("verification_evidence_source")
    independent = (
        decision.get("independent_verification")
        if isinstance(decision.get("independent_verification"), Mapping)
        else {}
    )
    independent_status = independent.get("status")
    if source != "owners" or independent.get("verification_evidence_source") != "owners":
        blockers.append("unverified_evidence_cannot_enter_trusted_experience")
    if decision.get("schema_version") != "athena.cognitive_decision.v1":
        blockers.append("verified_decision_schema_mismatch")
    if decision_state != "INDEPENDENT_EVIDENCE_RECORDED_PENDING_APPROVAL":
        if source == "owners":
            blockers.append("independent_verification_not_accepted")
        else:
            blockers.append("unverified_evidence_cannot_enter_trusted_experience")
    if independent_status != "EVIDENCE_RECORDED":
        if source == "owners":
            blockers.append("independent_verification_not_recorded")
    if not plan_digest or decision.get("plan_digest") != plan_digest:
        blockers.append("decision_plan_binding_mismatch")
    if decision.get("execution_authority") != "none":
        blockers.append("decision_authority_invalid")
    for field, expected in (
        ("execution_ready", False),
        ("production_promotion_allowed", False),
        ("claims_verified", False),
        ("verification_evidence_authenticity_verified", False),
    ):
        if decision.get(field) is not expected:
            blockers.append(f"decision_authority_invalid:{field}")
    approval = decision.get("approval_gate")
    if not isinstance(approval, Mapping):
        blockers.append("decision_approval_gate_missing")
    else:
        if approval.get("state") != "REQUIRED_NOT_GRANTED":
            blockers.append("decision_execution_approval_not_pending")
        if approval.get("execution_ready") is not False:
            blockers.append("decision_execution_ready_invalid")
    raw_collection = decision.get("owner_verification_evidence_collection")
    collection = raw_collection if isinstance(raw_collection, Mapping) else {}
    collected_count = collection.get("collected_count")
    if (
        isinstance(collected_count, bool)
        or not isinstance(collected_count, int)
        or collected_count < 1
    ):
        blockers.append("owner_collected_evidence_required")
    else:
        owner_collected = collected_count
    if collection.get("execution_authority") != "none":
        blockers.append("owner_collection_authority_invalid")
    if collection.get("evidence_authenticity_verified") is not False:
        blockers.append("owner_collection_authenticity_claim_invalid")
    targets = collection.get("targets")
    if not isinstance(targets, Sequence) or isinstance(targets, (str, bytes)):
        blockers.append("owner_collection_targets_invalid")
        targets = []
    for target in targets:
        if not isinstance(target, Mapping):
            continue
        if target.get("collection_status") != "COLLECTED":
            continue
        ref = target.get("evidence_ref")
        if isinstance(ref, str) and ref.strip():
            evidence_refs.append(ref.strip())
        if target.get("owner_record_authenticated") is not False:
            blockers.append("owner_record_authentication_claim_invalid")
    independent_targets = independent.get("targets")
    if (
        not isinstance(independent_targets, Sequence)
        or isinstance(independent_targets, (str, bytes))
        or not independent_targets
    ):
        blockers.append("independent_verification_targets_missing")
        independent_targets = []
    for target in independent_targets:
        if not isinstance(target, Mapping):
            continue
        evidence = target.get("evidence")
        if not isinstance(evidence, Mapping):
            blockers.append("independent_verification_evidence_missing")
            continue
        if evidence.get("evidence_source") != "owners":
            blockers.append("unverified_evidence_cannot_enter_trusted_experience")
        if evidence.get("collected_by_existing_owner") is not True:
            blockers.append("owner_collected_evidence_required")
        if evidence.get("caller_supplied_packet_not_authenticated") is not False:
            blockers.append("unverified_evidence_cannot_enter_trusted_experience")
        if evidence.get("owner_record_authenticated") is not False:
            blockers.append("owner_record_authentication_claim_invalid")
        ref = evidence.get("evidence_ref")
        if isinstance(ref, str) and ref.strip():
            evidence_refs.append(ref.strip())
    evidence_refs = sorted(set(evidence_refs))
    if not evidence_refs:
        blockers.append("owner_evidence_ref_required")
    awaiting_blockers = {
        "independent_verification_not_accepted",
        "independent_verification_not_recorded",
        "owner_collected_evidence_required",
        "independent_verification_targets_missing",
        "independent_verification_evidence_missing",
        "owner_evidence_ref_required",
    }
    unique_blockers = sorted(set(blockers))
    rejected = (
        bool(unique_blockers)
        and (
            source != "owners"
            or any(blocker not in awaiting_blockers for blocker in unique_blockers)
            or decision_state != "INDEPENDENT_EVIDENCE_RECORDED_PENDING_APPROVAL"
            and source != "owners"
        )
    )
    if unique_blockers and source == "owners" and all(
        blocker in awaiting_blockers for blocker in unique_blockers
    ):
        rejected = False
    return {
        "accepted": not unique_blockers,
        "rejected": rejected,
        "blockers": unique_blockers,
        "evidence_refs": evidence_refs,
        "owner_collected_count": owner_collected,
        "decision_state": decision_state,
        "verification_evidence_source": source,
        "independent_status": independent_status,
        "decision_digest": _digest(decision),
    }


def _evaluate_authoritative_acceptance(
    *,
    decision: Mapping[str, Any] | None,
    tenant_id: str,
    task_id: str,
    plan_digest: str | None,
    outcome_ref: str,
    outcome_status: str,
    acceptance_verifier: Any | None,
    acceptance_receipt: Mapping[str, Any] | None,
    checkpoint_binding: Mapping[str, Any] | None,
    acceptance_environment: str = "production",
    acceptance_now: str | None = None,
) -> dict[str, Any]:
    """Verify a run-bound checkpoint lineage and acceptance receipt."""
    binding_fields: dict[str, Any] = {}
    if isinstance(checkpoint_binding, Mapping) and (
        checkpoint_binding.get("verified") is True
    ):
        binding_fields = {
            "cognitive_run_id": checkpoint_binding.get("cognitive_run_id"),
            "checkpoint_version": checkpoint_binding.get("checkpoint_version"),
            "checkpoint_digest": checkpoint_binding.get("checkpoint_digest"),
        }
    binding = acceptance_binding_digest(
        tenant_id=tenant_id,
        task_id=task_id,
        plan_digest=plan_digest,
        outcome_ref=outcome_ref,
        outcome_status=outcome_status,
        decision=decision,
        **binding_fields,
    )
    base = {
        "status": "REJECTED",
        "blockers": [],
        "verified": False,
        "binding_digest": binding,
        "acceptance_ref": None,
        "accepted_by": None,
        "acceptance_authentication_source": None,
        "acceptance_receipt_digest": None,
        "receipt_id": None,
        "verifier_id": None,
        "authority_owner": None,
    }
    if not isinstance(checkpoint_binding, Mapping) or (
        checkpoint_binding.get("verified") is not True
        or checkpoint_binding.get("tenant_id") != tenant_id
        or not isinstance(checkpoint_binding.get("cognitive_run_id"), str)
        or not checkpoint_binding["cognitive_run_id"].strip()
        or isinstance(checkpoint_binding.get("checkpoint_version"), bool)
        or not isinstance(checkpoint_binding.get("checkpoint_version"), int)
        or checkpoint_binding["checkpoint_version"] < 1
        or not isinstance(checkpoint_binding.get("checkpoint_digest"), str)
        or len(checkpoint_binding["checkpoint_digest"]) != 64
    ):
        return {
            **base,
            "blockers": ["verified_run_checkpoint_binding_required"],
        }
    if acceptance_receipt is None:
        return {
            **base,
            "status": "PENDING",
            "blockers": ["authoritative_acceptance_receipt_required"],
        }
    if not isinstance(acceptance_receipt, Mapping):
        return {
            **base,
            "blockers": ["authoritative_acceptance_receipt_invalid"],
        }
    try:
        receipt_owner = _text(
            acceptance_receipt.get("authority_owner"),
            "acceptance_authority_owner",
            max_length=256,
        )
        receipt_ref = _text(
            acceptance_receipt.get("acceptance_ref"),
            "acceptance_ref",
            max_length=512,
        )
        verifier_id = _text(
            acceptance_receipt.get("verifier_id"),
            "acceptance_verifier_id",
            max_length=256,
        )
        receipt_id = _text(
            acceptance_receipt.get("receipt_id"),
            "acceptance_receipt_id",
            max_length=256,
        )
        issued_at = _now(acceptance_receipt.get("issued_at"))
        expires_at = _now(acceptance_receipt.get("expires_at"))
        checked_at = _now(acceptance_now)
    except ValueError:
        return {
            **base,
            "blockers": ["authoritative_acceptance_receipt_invalid"],
        }
    if not _after(expires_at, issued_at) or not (_after(checked_at, issued_at) or checked_at == issued_at) or not (_after(expires_at, checked_at)):
        return {
            **base,
            "blockers": ["authoritative_acceptance_receipt_outside_validity_window"],
            "receipt_id": receipt_id,
            "verifier_id": verifier_id,
            "authority_owner": receipt_owner,
        }
    binding = acceptance_binding_digest(
        tenant_id=tenant_id,
        task_id=task_id,
        plan_digest=plan_digest,
        outcome_ref=outcome_ref,
        outcome_status=outcome_status,
        decision=decision,
        cognitive_run_id=checkpoint_binding["cognitive_run_id"],
        checkpoint_version=checkpoint_binding["checkpoint_version"],
        checkpoint_digest=checkpoint_binding["checkpoint_digest"],
    )
    if (
        acceptance_receipt.get("schema_version") != ACCEPTANCE_RECEIPT_SCHEMA
        or acceptance_receipt.get("tenant_id") != tenant_id
        or acceptance_receipt.get("task_id") != task_id
        or acceptance_receipt.get("cognitive_run_id") != checkpoint_binding["cognitive_run_id"]
        or acceptance_receipt.get("checkpoint_version") != checkpoint_binding["checkpoint_version"]
        or acceptance_receipt.get("checkpoint_digest") != checkpoint_binding["checkpoint_digest"]
        or acceptance_receipt.get("outcome_ref") != outcome_ref
        or acceptance_receipt.get("outcome_status") != outcome_status
        or acceptance_receipt.get("accepted") is not True
        or acceptance_receipt.get("execution_authority") != "none"
        or acceptance_receipt.get("synthetic") is True
        or acceptance_receipt.get("binding_digest") != binding
    ):
        return {
            **base,
            "binding_digest": binding,
            "blockers": ["authoritative_acceptance_receipt_invalid"],
            "receipt_id": receipt_id,
            "verifier_id": verifier_id,
            "authority_owner": receipt_owner,
        }
    if acceptance_verifier is None:
        return {
            **base,
            "status": "PENDING",
            "binding_digest": binding,
            "blockers": ["authoritative_acceptance_owner_not_configured"],
            "acceptance_ref": receipt_ref,
            "accepted_by": receipt_owner,
            "receipt_id": receipt_id,
            "verifier_id": verifier_id,
            "authority_owner": receipt_owner,
        }
    configured_verifier_id = getattr(acceptance_verifier, "verifier_id", None)
    configured_authority = getattr(acceptance_verifier, "acceptance_authority", None)
    verifier_source = getattr(acceptance_verifier, "source", None)
    test_only = bool(getattr(acceptance_verifier, "test_only", False))
    if not isinstance(configured_verifier_id, str) or not configured_verifier_id.strip():
        configured_verifier_id = None
    if not isinstance(configured_authority, str) or not configured_authority.strip():
        configured_authority = None
    if configured_verifier_id != verifier_id or configured_authority != receipt_owner:
        return {
            **base,
            "binding_digest": binding,
            "blockers": ["authoritative_acceptance_verifier_identity_mismatch"],
            "receipt_id": receipt_id,
            "verifier_id": verifier_id,
            "authority_owner": receipt_owner,
        }
    if (
        acceptance_environment != "test"
        and (
            test_only
            or str(verifier_source or "").lower().startswith(("test", "fixture"))
        )
    ):
        return {
            **base,
            "binding_digest": binding,
            "blockers": ["test_acceptance_verifier_not_production"],
            "receipt_id": receipt_id,
            "verifier_id": verifier_id,
            "authority_owner": receipt_owner,
        }
    method = getattr(acceptance_verifier, "verify_acceptance", None)
    verify = method if callable(method) else acceptance_verifier
    if not callable(verify):
        return {
            **base,
            "binding_digest": binding,
            "blockers": ["authoritative_acceptance_verifier_invalid"],
            "receipt_id": receipt_id,
            "verifier_id": verifier_id,
        }
    try:
        verified = verify(
            dict(acceptance_receipt),
            binding_digest=binding,
            tenant_id=tenant_id,
        )
    except Exception:
        return {
            **base,
            "status": "PENDING",
            "binding_digest": binding,
            "blockers": ["authoritative_acceptance_verification_unavailable"],
            "acceptance_ref": receipt_ref,
            "accepted_by": receipt_owner,
            "receipt_id": receipt_id,
            "verifier_id": verifier_id,
            "authority_owner": receipt_owner,
        }
    if not isinstance(verified, Mapping):
        return {
            **base,
            "binding_digest": binding,
            "blockers": ["authoritative_acceptance_verification_invalid"],
            "receipt_id": receipt_id,
            "verifier_id": verifier_id,
        }
    if verified.get("verified") is not True:
        return {
            **base,
            "binding_digest": binding,
            "blockers": ["authoritative_acceptance_verification_failed"],
            "receipt_id": receipt_id,
            "verifier_id": verifier_id,
        }
    try:
        verified_owner = _text(
            verified.get("authority_owner") or receipt_owner,
            "acceptance_authority_owner",
            max_length=256,
        )
        verified_ref = _text(
            verified.get("acceptance_ref") or receipt_ref,
            "acceptance_ref",
            max_length=512,
        )
        source = _text(
            verified.get("source"),
            "acceptance_authentication_source",
            max_length=128,
        )
        verified_verifier = _text(
            verified.get("verifier_id"),
            "acceptance_verifier_id",
            max_length=256,
        )
        verified_authority = _text(
            verified.get("acceptance_authority"),
            "acceptance_authority",
            max_length=256,
        )
        verified_checked_at = _now(verified.get("checked_at"))
    except ValueError:
        return {
            **base,
            "binding_digest": binding,
            "blockers": ["authoritative_acceptance_verification_invalid"],
            "receipt_id": receipt_id,
            "verifier_id": verifier_id,
        }
    if (
        verified_owner != receipt_owner
        or verified_ref != receipt_ref
        or verified_verifier != verifier_id
        or verified_authority != receipt_owner
        or verified.get("receipt_authenticity_verified") is not True
        or not (_after(verified_checked_at, issued_at) or verified_checked_at == issued_at)
        or not _after(expires_at, verified_checked_at)
    ):
        return {
            **base,
            "binding_digest": binding,
            "blockers": ["authoritative_acceptance_verification_mismatch"],
            "receipt_id": receipt_id,
            "verifier_id": verifier_id,
            "authority_owner": receipt_owner,
        }
    if acceptance_environment != "test" and source.lower().startswith(("test", "fixture")):
        return {
            **base,
            "binding_digest": binding,
            "blockers": ["test_acceptance_verifier_not_production"],
            "receipt_id": receipt_id,
            "verifier_id": verifier_id,
            "authority_owner": receipt_owner,
        }
    return {
        **base,
        "status": "ACCEPTED",
        "verified": True,
        "acceptance_ref": receipt_ref,
        "accepted_by": verified_owner,
        "acceptance_authentication_source": source,
        "acceptance_receipt_digest": _digest(acceptance_receipt),
        "receipt_id": receipt_id,
        "verifier_id": verifier_id,
        "authority_owner": verified_authority,
    }


def _lifecycle_trace(
    *,
    state: str,
    candidate: Mapping[str, Any],
    owner_review_present: bool,
    independently_verified: bool,
    recorded_at: str,
    detail: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    trace: list[dict[str, Any]] = [{
        "state": "PROPOSED_HYPOTHESIS",
        "recorded_at": recorded_at,
        "model_generated_only": True,
        "execution_authority": "none",
    }]
    model_confidence = candidate.get("model_confidence")
    if model_confidence is not None:
        trace.append({
            "state": "MODEL_ASSESSED",
            "recorded_at": recorded_at,
            "model_confidence_is_truth": False,
            "execution_authority": "none",
        })
    if owner_review_present:
        trace.append({
            "state": "OWNER_REVIEWED_EVIDENCE",
            "recorded_at": recorded_at,
            "evidence_source": "existing_owner_collection",
            "evidence_authenticity_verified": False,
            "execution_authority": "none",
        })
    if independently_verified:
        trace.append({
            "state": "INDEPENDENTLY_VERIFIED",
            "recorded_at": recorded_at,
            "verification_owner": "empire_os.cognitive_decision.evaluate_plan_decision",
            "execution_approval_granted": False,
            "execution_authority": "none",
        })
    trace.append({
        "state": state,
        "recorded_at": recorded_at,
        "detail": dict(detail or {}),
        "execution_authority": "none",
    })
    return trace


def _base_review(
    candidate: Mapping[str, Any],
    *,
    existing_records: Sequence[Mapping[str, Any]],
    recorded_at: str,
    acceptance_verifier: Any | None = None,
    acceptance_receipt: Mapping[str, Any] | None = None,
    checkpoint_binding: Mapping[str, Any] | None = None,
    acceptance_environment: str = "production",
    acceptance_now: str | None = None,
) -> dict[str, Any]:
    if not isinstance(candidate, Mapping):
        raise ValueError("experience_candidate_invalid")
    tenant_id = _text(candidate.get("tenant_id"), "tenant_id", max_length=256)
    task_id = _text(candidate.get("task_id"), "task_id", max_length=256)
    objective = _text(
        candidate.get("objective"), "objective", max_length=MAX_OBJECTIVE_LENGTH
    )
    lesson = _text(candidate.get("lesson"), "lesson", max_length=MAX_LESSON_LENGTH)
    task_type = _text(
        candidate.get("task_type") or "planning",
        "task_type",
        max_length=64,
    )
    summary = _text(
        candidate.get("summary") or lesson,
        "summary",
        required=False,
        max_length=MAX_LESSON_LENGTH,
    ) or lesson
    outcome_ref = _text(
        candidate.get("outcome_ref"), "outcome_ref", max_length=512
    )
    outcome_status = candidate.get("outcome_status")
    plan_digest = candidate.get("plan_digest")
    if plan_digest is not None:
        plan_digest = _text(plan_digest, "plan_digest", max_length=64)
    blocking_rejections: list[str] = []
    incomplete: list[str] = []
    if outcome_status not in OUTCOME_STATUSES:
        blocking_rejections.append("outcome_status_invalid")
    if not plan_digest:
        incomplete.append("plan_digest_required")
    if candidate.get("synthetic") is True:
        blocking_rejections.append("synthetic_experience_not_allowed")
    supersedes = candidate.get("supersedes")
    if supersedes is not None:
        supersedes = _text(supersedes, "supersedes", max_length=64)
    decision = candidate.get("decision")
    acceptance = _acceptance_check(decision, plan_digest=plan_digest)
    if acceptance["rejected"]:
        blocking_rejections.extend(acceptance["blockers"])
    else:
        incomplete.extend(acceptance["blockers"])
    candidate_evidence = _string_list(candidate.get("evidence_refs"), "evidence_refs")
    evidence_refs = sorted(set([*candidate_evidence, *acceptance["evidence_refs"]]))
    entity_refs = sorted(
        set(
            [
                task_id,
                *(
                    [candidate["selected_option_id"]]
                    if isinstance(candidate.get("selected_option_id"), str)
                    and candidate["selected_option_id"].strip()
                    else []
                ),
                *_string_list(candidate.get("entity_refs"), "entity_refs"),
            ]
        )
    )
    topic_keys = sorted(
        set(
            [
                task_type,
                *_string_list(candidate.get("topic_keys"), "topic_keys"),
            ]
        )
    )
    scope_key = _scope_key(tenant_id, task_id, plan_digest)
    model_confidence = candidate.get("model_confidence")
    if isinstance(model_confidence, bool) or not isinstance(
        model_confidence, (int, float)
    ):
        model_confidence = None
    elif not 0.0 <= float(model_confidence) <= 1.0:
        model_confidence = None

    acceptance_result: dict[str, Any] = {}
    if blocking_rejections:
        state = "REJECTED"
        blockers = sorted(set(blocking_rejections))
    elif incomplete:
        state = "INCOMPLETE"
        blockers = sorted(set(incomplete))
    else:
        decision_mapping = decision if isinstance(decision, Mapping) else None
        acceptance_result = _evaluate_authoritative_acceptance(
            decision=decision_mapping,
            tenant_id=tenant_id,
            task_id=task_id,
            plan_digest=plan_digest,
            outcome_ref=outcome_ref,
            outcome_status=outcome_status,
            acceptance_verifier=acceptance_verifier,
            acceptance_receipt=acceptance_receipt,
            checkpoint_binding=checkpoint_binding,
            acceptance_environment=acceptance_environment,
            acceptance_now=acceptance_now,
        )
        if acceptance_result["status"] == "ACCEPTED":
            state = "ACCEPTED"
            blockers = []
        elif acceptance_result["status"] == "PENDING":
            state = "VERIFIED_PENDING_ACCEPTANCE"
            blockers = sorted(set(acceptance_result["blockers"]))
        else:
            state = "REJECTED"
            blockers = sorted(set(acceptance_result["blockers"]))

    conflict_with: list[str] = []
    if state == "ACCEPTED" and isinstance(acceptance_result, Mapping):
        receipt_digest = acceptance_result.get("acceptance_receipt_digest")
        receipt_id = acceptance_result.get("receipt_id")
        candidate_content = _content_from_candidate(candidate)
        for row in existing_records:
            acceptance_row = row.get("acceptance")
            if not isinstance(acceptance_row, Mapping):
                continue
            if (
                row.get("state") != "ACCEPTED"
                or acceptance_row.get("acceptance_authenticated") is not True
            ):
                continue
            same_receipt = (
                receipt_digest is not None
                and acceptance_row.get("acceptance_receipt_digest") == receipt_digest
            ) or (
                receipt_id is not None
                and acceptance_row.get("acceptance_receipt_id") == receipt_id
            )
            if not same_receipt:
                continue
            if (
                row.get("tenant_id") == tenant_id
                and row.get("scope_key") == scope_key
                and row.get("state") == "ACCEPTED"
                and _content_digest(row) == candidate_content
                and row.get("supersedes") == supersedes
            ):
                continue
            state = "REJECTED"
            blockers = ["acceptance_receipt_replay_detected"]
            conflict_with = [str(row.get("experience_id"))]
            break
    if supersedes is not None and state != "REJECTED":
        target = next(
            (
                row
                for row in existing_records
                if row.get("experience_id") == supersedes
                and row.get("tenant_id") == tenant_id
            ),
            None,
        )
        if target is None:
            state = "REJECTED"
            blockers = sorted(set([*blockers, "supersedes_target_not_found"]))
        elif target.get("state") in {"REJECTED", "CONTRADICTED", "INCOMPLETE"}:
            state = "REJECTED"
            blockers = sorted(
                set([*blockers, "rejected_or_contradicted_experience_cannot_be_superseded"])
            )
        elif target.get("scope_key") != scope_key:
            state = "REJECTED"
            blockers = sorted(set([*blockers, "supersedes_scope_mismatch"]))

    if state == "ACCEPTED":
        candidate_content = _content_from_candidate(candidate)
        exact_accepted = any(
            row.get("tenant_id") == tenant_id
            and row.get("scope_key") == scope_key
            and row.get("state") == "ACCEPTED"
            and _content_digest(row) == candidate_content
            and row.get("supersedes") == supersedes
            for row in existing_records
        )
        exact_contradicted = next(
            (
                row
                for row in existing_records
                if row.get("tenant_id") == tenant_id
                and row.get("scope_key") == scope_key
                and row.get("state") == "CONTRADICTED"
                and _content_digest(row) == candidate_content
                and row.get("supersedes") == supersedes
            ),
            None,
        )
        if exact_accepted:
            pass
        elif exact_contradicted is not None:
            state = "CONTRADICTED"
            blockers = [
                "contradictory_verified_experience_requires_reconciliation"
            ]
            conflict_with = list(exact_contradicted.get("conflict_with") or [])
        else:
            active_existing = [
                row
                for row in existing_records
                if row.get("tenant_id") == tenant_id
                and row.get("scope_key") == scope_key
                and row.get("state") == "ACCEPTED"
                and (
                    supersedes is None or row.get("experience_id") != supersedes
                )
                and not any(
                    other.get("state") == "ACCEPTED"
                    and other.get("supersedes") == row.get("experience_id")
                    for other in existing_records
                )
            ]
            conflicts = [
                row
                for row in active_existing
                if _content_digest(row) != candidate_content
            ]
            contradiction_existing = [
                row
                for row in existing_records
                if row.get("tenant_id") == tenant_id
                and row.get("scope_key") == scope_key
                and row.get("state") == "CONTRADICTED"
                and _content_digest(row) != candidate_content
            ]
            conflict_ids = sorted(
                {
                    str(row.get("experience_id"))
                    for row in conflicts
                }
                | {
                    str(row.get("experience_id"))
                    for row in contradiction_existing
                }
            )
            if conflicts or contradiction_existing:
                state = "CONTRADICTED"
                blockers = [
                    "contradictory_verified_experience_requires_reconciliation"
                ]
                conflict_with = conflict_ids

    owner_review_present = bool(
        acceptance["owner_collected_count"] > 0
        and acceptance["verification_evidence_source"] == "owners"
    )
    independently_verified = bool(
        acceptance["accepted"]
        and state in {
            "ACCEPTED",
            "CONTRADICTED",
            "VERIFIED_PENDING_ACCEPTANCE",
        }
    )
    decision_mapping = decision if isinstance(decision, Mapping) else None
    acceptance_authenticated = bool(
        state == "ACCEPTED" and acceptance_result.get("verified") is True
    )
    if state == "ACCEPTED" and acceptance_authenticated:
        acceptance_block = {
            "acceptance_status": "ACCEPTED_FOR_LEARNING_CORPUS",
            "acceptance_environment": acceptance_environment,
            "test_only": acceptance_environment == "test",
            "basis": "authoritative_acceptance_verifier_verified_receipt",
            "decision_state": acceptance["decision_state"],
            "decision_digest": acceptance["decision_digest"],
            "verification_evidence_source": acceptance["verification_evidence_source"],
            "verification_evidence_authenticity_verified": False,
            "owner_record_authenticated": False,
            "acceptance_authenticated": True,
            "acceptance_authentication_source": acceptance_result.get(
                "acceptance_authentication_source"
            ),
            "acceptance_ref": acceptance_result.get("acceptance_ref"),
            "accepted_by": acceptance_result.get("accepted_by"),
            "acceptance_receipt_digest": acceptance_result.get(
                "acceptance_receipt_digest"
            ),
            "acceptance_receipt_id": acceptance_result.get("receipt_id"),
            "acceptance_verifier_id": acceptance_result.get("verifier_id"),
            "acceptance_binding_digest": acceptance_result.get("binding_digest"),
            "execution_approval_granted": False,
            "learning_use_only": True,
            "execution_authority": "none",
        }
    elif state == "VERIFIED_PENDING_ACCEPTANCE":
        acceptance_block = {
            "acceptance_status": "PENDING_AUTHORITATIVE_ACCEPTANCE",
            "acceptance_environment": acceptance_environment,
            "test_only": acceptance_environment == "test",
            "basis": "owner_verified_evidence_awaiting_authoritative_acceptance",
            "decision_state": acceptance["decision_state"],
            "decision_digest": acceptance["decision_digest"],
            "verification_evidence_source": acceptance["verification_evidence_source"],
            "verification_evidence_authenticity_verified": False,
            "owner_record_authenticated": False,
            "acceptance_authenticated": False,
            "acceptance_authentication_source": None,
            "acceptance_ref": acceptance_result.get("acceptance_ref"),
            "accepted_by": None,
            "acceptance_receipt_digest": acceptance_result.get(
                "acceptance_receipt_digest"
            ),
            "acceptance_receipt_id": acceptance_result.get("receipt_id"),
            "acceptance_verifier_id": acceptance_result.get("verifier_id"),
            "acceptance_binding_digest": acceptance_result.get("binding_digest"),
            "execution_approval_granted": False,
            "learning_use_only": True,
            "execution_authority": "none",
        }
    else:
        acceptance_block = {
            "acceptance_status": f"NOT_ACCEPTED:{state}",
            "acceptance_environment": acceptance_environment,
            "test_only": acceptance_environment == "test",
            "basis": "trusted_learning_promotion_gate",
            "decision_state": acceptance["decision_state"],
            "decision_digest": acceptance["decision_digest"],
            "verification_evidence_source": acceptance["verification_evidence_source"],
            "verification_evidence_authenticity_verified": False,
            "owner_record_authenticated": False,
            "acceptance_authenticated": False,
            "acceptance_authentication_source": None,
            "acceptance_ref": None,
            "accepted_by": None,
            "acceptance_receipt_digest": None,
            "acceptance_receipt_id": acceptance_result.get("receipt_id") if acceptance_result else None,
            "acceptance_verifier_id": acceptance_result.get("verifier_id") if acceptance_result else None,
            "acceptance_binding_digest": acceptance_result.get("binding_digest") if acceptance_result else None,
            "execution_approval_granted": False,
            "learning_use_only": True,
            "execution_authority": "none",
        }
    outcome_block = {
        "outcome_ref": outcome_ref,
        "outcome_status": outcome_status,
        "outcome_verified_by_owner": state in {
            "ACCEPTED",
            "CONTRADICTED",
            "VERIFIED_PENDING_ACCEPTANCE",
        },
        "outcome_authoritatively_accepted": bool(
            state == "ACCEPTED" and acceptance_authenticated
        ),
        "execution_approval_granted": False,
        "execution_authority": "none",
    }
    provenance = {
        "source_cognitive_run_id": candidate.get("source_cognitive_run_id"),
        "source_engine_run_id": candidate.get("source_engine_run_id"),
        "task_id": task_id,
        "plan_digest": plan_digest,
        "selected_option_id": candidate.get("selected_option_id"),
        "evidence_refs": evidence_refs,
        "owner_collected_evidence_count": acceptance["owner_collected_count"],
        "verification_evidence_source": acceptance["verification_evidence_source"],
        "decision_state": acceptance["decision_state"],
        "decision_digest": acceptance["decision_digest"],
        "evidence_authenticity_verified": False,
        "owner_record_authenticated": False,
        "claims_verified": False,
        "run_checkpoint": (
            dict(checkpoint_binding) if isinstance(checkpoint_binding, Mapping) else None
        ),
        "execution_authority": "none",
    }
    quality = {
        "confidence": 0.8 if state == "ACCEPTED" else 0.0,
        "confidence_basis": (
            "owner_collected_independent_evidence_present"
            if state == "ACCEPTED"
            else "not_promoted"
        ),
        "confidence_is_model_truth": False,
        "model_confidence": model_confidence,
        "model_confidence_is_truth": False,
        "calibration_verified": False,
        "reasoning_quality_state": candidate.get("reasoning_quality_state"),
        "evidence_ref_count": len(evidence_refs),
        "owner_collected_evidence_count": acceptance["owner_collected_count"],
    }
    lifecycle_trace = _lifecycle_trace(
        state=state,
        candidate=candidate,
        owner_review_present=owner_review_present,
        independently_verified=independently_verified,
        recorded_at=recorded_at,
        detail={"blockers": blockers, "conflict_with": conflict_with},
    )
    record: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "tenant_id": tenant_id,
        "state": state,
        "trusted_for_retrieval": state == "ACCEPTED",
        "task_id": task_id,
        "task_type": task_type,
        "objective": objective,
        "lesson": lesson,
        "summary": summary,
        "plan_digest": plan_digest,
        "selected_option_id": candidate.get("selected_option_id"),
        "scope_key": scope_key,
        "outcome": outcome_block,
        "outcome_ref": outcome_ref,
        "outcome_status": outcome_status,
        "provenance": provenance,
        "acceptance": acceptance_block,
        "quality": quality,
        "blockers": blockers,
        "conflict_with": conflict_with,
        "supersedes": supersedes,
        "evidence_refs": evidence_refs,
        "entity_refs": entity_refs,
        "topic_keys": topic_keys,
        "lifecycle_trace": lifecycle_trace,
        "model_confidence_is_truth": False,
        "synthetic": False,
        "execution_approval_granted": False,
        "execution_authority": "none",
        "decision_owner_reference": (
            "empire_os.cognitive_decision.evaluate_plan_decision"
            if decision_mapping is not None
            else None
        ),
    }
    id_payload = {
        "tenant_id": tenant_id,
        "task_id": task_id,
        "plan_digest": plan_digest,
        "scope_key": scope_key,
        "outcome_ref": outcome_ref,
        "outcome_status": outcome_status,
        "lesson": lesson,
        "source_cognitive_run_id": candidate.get("source_cognitive_run_id"),
        "source_engine_run_id": candidate.get("source_engine_run_id"),
        "evidence_refs": evidence_refs,
        "state": state,
        "supersedes": supersedes,
        "conflict_with": conflict_with,
        "acceptance_status": acceptance_block.get("acceptance_status"),
        "acceptance_authenticated": acceptance_block.get("acceptance_authenticated"),
        "acceptance_authentication_source": acceptance_block.get(
            "acceptance_authentication_source"
        ),
        "acceptance_ref": acceptance_block.get("acceptance_ref"),
        "accepted_by": acceptance_block.get("accepted_by"),
        "checkpoint_digest": (
            checkpoint_binding.get("checkpoint_digest")
            if isinstance(checkpoint_binding, Mapping)
            else None
        ),
    }
    record["experience_id"] = f"{EXPERIENCE_ID_PATTERN}{_digest(id_payload)[:24]}"
    record["record_digest"] = _digest({
        key: value
        for key, value in record.items()
        if key not in {"record_digest", "recorded_at"}
    })
    record["recorded_at"] = recorded_at
    return record


def review_experience_candidate(
    candidate: Mapping[str, Any],
    *,
    existing_records: Sequence[Mapping[str, Any]] | None = None,
    recorded_at: str | None = None,
) -> dict[str, Any]:
    """Deterministically evaluate a candidate without writing anything."""
    timestamp = _now(recorded_at)
    records = list(existing_records or [])
    record = _base_review(
        candidate,
        existing_records=records,
        recorded_at=timestamp,
    )
    return record


def _validate_record(
    payload: Any,
    *,
    tenant_id: str,
    expected_id: str,
) -> dict[str, Any]:
    if not isinstance(payload, Mapping):
        raise ValueError("experience_record_invalid")
    if payload.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("experience_record_schema_mismatch")
    if payload.get("tenant_id") != tenant_id:
        raise ValueError("experience_record_tenant_mismatch")
    if payload.get("experience_id") != expected_id:
        raise ValueError("experience_record_id_mismatch")
    if payload.get("execution_authority") != "none":
        raise ValueError("experience_record_authority_invalid")
    if payload.get("execution_approval_granted") is not False:
        raise ValueError("experience_record_authority_invalid")
    if payload.get("synthetic") is not False:
        raise ValueError("experience_record_synthetic_invalid")
    if payload.get("model_confidence_is_truth") is not False:
        raise ValueError("experience_record_confidence_invalid")
    state = payload.get("state")
    if state not in EXPERIENCE_STATES:
        raise ValueError("experience_record_state_invalid")
    if payload.get("trusted_for_retrieval") is not (state == "ACCEPTED"):
        raise ValueError("experience_record_trust_inconsistent")
    digest = payload.get("record_digest")
    if not isinstance(digest, str) or len(digest) != 64:
        raise ValueError("experience_record_digest_missing")
    body = {
        key: value
        for key, value in payload.items()
        if key not in {"record_digest", "recorded_at"}
    }
    if _digest(body) != digest:
        raise ValueError("experience_record_digest_mismatch")
    _now(payload.get("recorded_at"))
    outcome = payload.get("outcome")
    provenance = payload.get("provenance")
    acceptance = payload.get("acceptance")
    quality = payload.get("quality")
    if not all(
        isinstance(value, Mapping)
        for value in (outcome, provenance, acceptance, quality)
    ):
        raise ValueError("experience_record_sections_invalid")
    if state == "ACCEPTED":
        if acceptance.get("acceptance_status") != "ACCEPTED_FOR_LEARNING_CORPUS":
            raise ValueError("experience_record_acceptance_invalid")
        if acceptance.get("acceptance_authenticated") is not True:
            raise ValueError("experience_record_acceptance_unauthenticated")
        if acceptance.get("acceptance_environment") not in {"production", "test"}:
            raise ValueError("experience_record_acceptance_invalid")
        if acceptance.get("test_only") is not (
            acceptance.get("acceptance_environment") == "test"
        ):
            raise ValueError("experience_record_acceptance_invalid")
        if not all(
            isinstance(acceptance.get(field), str)
            and acceptance.get(field).strip()
            for field in (
                "acceptance_authentication_source",
                "acceptance_ref",
                "accepted_by",
                "acceptance_receipt_digest",
                "acceptance_receipt_id",
                "acceptance_verifier_id",
            )
        ):
            raise ValueError("experience_record_acceptance_invalid")
        if acceptance.get("execution_approval_granted") is not False:
            raise ValueError("experience_record_authority_invalid")
        if provenance.get("verification_evidence_source") != "owners":
            raise ValueError("experience_record_unverified")
        checkpoint_binding = provenance.get("run_checkpoint")
        if not isinstance(checkpoint_binding, Mapping) or (
            checkpoint_binding.get("verified") is not True
        ):
            raise ValueError("experience_record_checkpoint_binding_required")
        refs = provenance.get("evidence_refs")
        if not isinstance(refs, list) or not refs:
            raise ValueError("experience_record_evidence_required")
        if outcome.get("outcome_verified_by_owner") is not True:
            raise ValueError("experience_record_outcome_unverified")
        if outcome.get("outcome_authoritatively_accepted") is not True:
            raise ValueError("experience_record_acceptance_unauthenticated")
    elif state == "VERIFIED_PENDING_ACCEPTANCE":
        if acceptance.get("acceptance_status") != "PENDING_AUTHORITATIVE_ACCEPTANCE":
            raise ValueError("experience_record_acceptance_invalid")
        if acceptance.get("acceptance_authenticated") is not False:
            raise ValueError("experience_record_acceptance_invalid")
    return json.loads(json.dumps(dict(payload)))


def _read_tenant_records(
    root: Path, tenant_id: str
) -> tuple[list[dict[str, Any]], str | None, str | None]:
    """Return (records, status, reason); fail closed on corrupt records."""
    tenant_dir = _tenant_dir(root, tenant_id)
    if root.is_symlink() or tenant_dir.is_symlink():
        return [], "INVALID_HOLD", "experience_ledger_symlink_not_allowed"
    if not tenant_dir.is_dir():
        return [], "AVAILABLE", None
    files = sorted(
        entry
        for entry in tenant_dir.iterdir()
        if entry.is_file() or entry.is_symlink()
    )
    if len(files) > MAX_EXPERIENCE_FILES:
        return [], "INVALID_HOLD", "experience_ledger_retention_limit_exceeded"
    records: list[dict[str, Any]] = []
    for path in files:
        if path.is_symlink() or not path.name.endswith(".json"):
            return [], "INVALID_HOLD", "experience_ledger_corrupt_or_unbound"
        if path.stat().st_size > MAX_EXPERIENCE_BYTES:
            return [], "INVALID_HOLD", "experience_ledger_record_too_large"
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValueError):
            return [], "INVALID_HOLD", "experience_ledger_corrupt_or_unbound"
        expected_id = path.stem
        if not expected_id.startswith(EXPERIENCE_ID_PATTERN):
            return [], "INVALID_HOLD", "experience_ledger_corrupt_or_unbound"
        try:
            record = _validate_record(
                payload,
                tenant_id=tenant_id,
                expected_id=expected_id,
            )
        except ValueError:
            return [], "INVALID_HOLD", "experience_ledger_corrupt_or_unbound"
        records.append(record)
    records.sort(key=lambda row: (str(row.get("recorded_at")), row["experience_id"]))
    return records, "AVAILABLE", None


def _analyze_records(
    records: Sequence[Mapping[str, Any]], *, tenant_id: str
) -> dict[str, Any]:
    superseded_by: dict[str, str] = {}
    accepted_by_id = {
        row["experience_id"]: row
        for row in records
        if row["state"] == "ACCEPTED"
    }
    for row in records:
        target = row.get("supersedes")
        if row["state"] != "ACCEPTED" or not isinstance(target, str):
            continue
        target_row = accepted_by_id.get(target)
        if target_row is None:
            continue
        if target_row.get("scope_key") != row.get("scope_key"):
            continue
        superseded_by[target] = row["experience_id"]
    active_accepted = [
        row
        for row in records
        if row["state"] == "ACCEPTED"
        and row["experience_id"] not in superseded_by
    ]
    scope_keys = sorted(
        {
            str(row.get("scope_key"))
            for row in records
            if row.get("scope_key")
            and row["state"] in {"ACCEPTED", "CONTRADICTED"}
        }
    )
    conflicts: list[dict[str, Any]] = []
    conflicted_ids: set[str] = set()
    for scope_key in scope_keys:
        accepted_here = [
            row for row in active_accepted if row.get("scope_key") == scope_key
        ]
        contradicted_here = [
            row
            for row in records
            if row.get("scope_key") == scope_key
            and row["state"] == "CONTRADICTED"
        ]
        content_digests = {
            _content_digest(
                {
                    "outcome_status": row.get("outcome_status"),
                    "outcome_ref": row.get("outcome_ref"),
                    "lesson": row.get("lesson"),
                }
            )
            for row in accepted_here
        }
        if len(content_digests) > 1 or (accepted_here and contradicted_here):
            ids = sorted(
                {row["experience_id"] for row in accepted_here}
                | {row["experience_id"] for row in contradicted_here}
            )
            conflicted_ids.update(row["experience_id"] for row in accepted_here)
            conflicts.append({
                "scope_key": scope_key,
                "tenant_id": tenant_id,
                "experience_ids": ids,
                "state": "CONTRADICTION_HOLD",
                "blocker": "contradictory_verified_experience_requires_reconciliation",
                "execution_authority": "none",
            })
    return {
        "superseded_by": superseded_by,
        "active_accepted": active_accepted,
        "conflicted_ids": conflicted_ids,
        "conflicts": conflicts,
    }


def _candidate_for_retrieval(
    record: Mapping[str, Any],
    *,
    analysis: Mapping[str, Any],
    tenant_id: str,
    allow_test_acceptance: bool = False,
) -> dict[str, Any]:
    experience_id = record["experience_id"]
    state = record["state"]
    acceptance = record.get("acceptance") or {}
    blockers: list[str] = []
    if state == "ACCEPTED":
        if (
            acceptance.get("test_only") is True
            or acceptance.get("acceptance_environment") != "production"
        ) and not allow_test_acceptance:
            blockers.append("test_only_acceptance_excluded_from_trusted_retrieval")
        if experience_id in analysis["superseded_by"]:
            blockers.append(
                f"superseded_by:{analysis['superseded_by'][experience_id]}"
            )
        if experience_id in analysis["conflicted_ids"]:
            blockers.append("contradictory_verified_experience_requires_reconciliation")
    else:
        blockers.extend(record.get("blockers") or [])
        if state == "CONTRADICTED":
            blockers.append("contradictory_verified_experience_requires_reconciliation")
        elif state == "VERIFIED_PENDING_ACCEPTANCE":
            blockers.append("experience_not_accepted:verified_pending_acceptance")
        else:
            blockers.append(f"experience_not_accepted:{state.lower()}")
    blockers = sorted(set(blockers))
    ref = f"experience:{experience_id}"
    raw = {
        "memory_type": "outcome_conditioned",
        "ref": ref,
        "evidence_refs": list(record.get("evidence_refs") or []),
        "verified_outcome": state == "ACCEPTED",
        "outcome_ref": record.get("outcome_ref"),
        "synthetic": False,
    }
    token = sha256(tenant_id.encode("utf-8")).hexdigest()[:24]
    return {
        "owner": "athena_verified_experience",
        "source_ref": f"{LEDGER_SOURCE}/tenant_{token}/{experience_id}.json",
        "source_snapshot_sha256": None,
        "tenant_id": tenant_id,
        "entity_refs": list(record.get("entity_refs") or []),
        "topic_keys": list(record.get("topic_keys") or []),
        "raw": raw,
        "pre_review_blockers": blockers,
        "metadata": {
            "experience_id": experience_id,
            "state": state,
            "trusted_for_retrieval": state == "ACCEPTED" and not blockers,
            "task_id": record.get("task_id"),
            "plan_digest": record.get("plan_digest"),
            "scope_key": record.get("scope_key"),
            "outcome_status": record.get("outcome_status"),
            "outcome_ref": record.get("outcome_ref"),
            "provenance": dict(record.get("provenance") or {}),
            "acceptance": dict(record.get("acceptance") or {}),
            "quality": dict(record.get("quality") or {}),
            "supersedes": record.get("supersedes"),
            "conflict_with": list(record.get("conflict_with") or []),
            "recorded_at": record.get("recorded_at"),
            "execution_authority": "none",
        },
    }


def load_verified_experiences(
    repo_root: str | Path | None = None,
    *,
    ledger_root: str | Path | None = None,
    tenant_id: str | None = None,
    allow_test_acceptance: bool = False,
) -> dict[str, Any]:
    """Read the tenant-scoped verified-experience ledger without writing."""
    base = {
        "schema_version": LEDGER_SCHEMA_VERSION,
        "status": "UNAVAILABLE",
        "reason": None,
        "tenant_id": None,
        "source_ref": LEDGER_SOURCE,
        "candidates": [],
        "candidate_count": 0,
        "trusted_count": 0,
        "excluded_count": 0,
        "conflicts": [],
        "read_only": True,
        "memory_write_performed": False,
        "persistence_performed": False,
        "execution_authority": "none",
    }
    if tenant_id is None:
        return {
            **base,
            "reason": "tenant_scope_required_for_verified_experience",
        }
    try:
        tenant = _text(tenant_id, "tenant_id", max_length=256)
    except ValueError as exc:
        return {**base, "status": "INVALID_HOLD", "reason": str(exc)}
    root = _root(repo_root, ledger_root)
    records, status, reason = _read_tenant_records(root, tenant)
    if status != "AVAILABLE":
        return {
            **base,
            "status": status,
            "reason": reason,
            "tenant_id": tenant,
        }
    analysis = _analyze_records(records, tenant_id=tenant)
    candidates = [
        _candidate_for_retrieval(
            record,
            analysis=analysis,
            tenant_id=tenant,
            allow_test_acceptance=bool(allow_test_acceptance),
        )
        for record in records
    ]
    trusted_count = sum(
        1
        for candidate in candidates
        if candidate["metadata"]["trusted_for_retrieval"]
    )
    return {
        **base,
        "status": "AVAILABLE",
        "reason": None,
        "tenant_id": tenant,
        "candidates": candidates,
        "candidate_count": len(candidates),
        "trusted_count": trusted_count,
        "excluded_count": len(candidates) - trusted_count,
        "conflicts": analysis["conflicts"],
        "read_only": True,
    }


def _record_experience_candidate_internal(
    candidate: Mapping[str, Any],
    *,
    repo_root: str | Path | None = None,
    ledger_root: str | Path | None = None,
    recorded_at: str | None = None,
    acceptance_receipt: Mapping[str, Any] | None = None,
    checkpoint_binding: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    if not isinstance(candidate, Mapping):
        raise ValueError("experience_candidate_invalid")
    context = _resolve_acceptance_context()
    if not isinstance(context, Mapping):
        raise ValueError("acceptance_context_invalid")
    acceptance_environment = context.get("environment", "production")
    if acceptance_environment not in {"production", "test"}:
        raise ValueError("acceptance_environment_invalid")
    acceptance_verifier = context.get("verifier")
    acceptance_now = context.get("now")
    tenant_id = _text(candidate.get("tenant_id"), "tenant_id", max_length=256)
    timestamp = _now(recorded_at)
    root = _root(repo_root, ledger_root)
    existing, status, reason = _read_tenant_records(root, tenant_id)
    if status != "AVAILABLE":
        raise ValueError(f"experience_ledger_invalid_hold:{reason}")
    record = _base_review(
        candidate,
        existing_records=existing,
        recorded_at=timestamp,
        acceptance_verifier=acceptance_verifier,
        acceptance_receipt=acceptance_receipt,
        checkpoint_binding=checkpoint_binding,
        acceptance_environment=acceptance_environment,
        acceptance_now=acceptance_now,
    )
    expected_id = record["experience_id"]
    # Verify the record digest before publication; retrieval validates the
    # same digest on every read.
    _validate_record(record, tenant_id=tenant_id, expected_id=expected_id)
    tenant_dir = _tenant_dir(root, tenant_id)
    path = tenant_dir / f"{expected_id}.json"
    created = write_immutable_json(path, record)
    if created:
        stored = record
        replay = False
    else:
        if path.is_symlink() or not path.is_file():
            raise ValueError("experience_ledger_corrupt_or_unbound")
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            stored = _validate_record(
                payload,
                tenant_id=tenant_id,
                expected_id=expected_id,
            )
        except (OSError, UnicodeError, ValueError):
            raise ValueError("experience_ledger_corrupt_or_unbound") from None
        if stored.get("record_digest") != record["record_digest"]:
            raise ValueError("experience_id_conflict")
        replay = True
    return {
        "schema_version": "athena.experience_record_result.v1",
        "created": created,
        "idempotent_replay": replay,
        "experience": stored,
        "trusted_for_retrieval": stored["state"] == "ACCEPTED",
        "experience_ledger_write_performed": created,
        "memory_write_performed": False,
        "external_actions_performed": False,
        "execution_approval_granted": False,
        "execution_authority": "none",
    }


def record_experience_candidate(
    candidate: Mapping[str, Any],
    *,
    repo_root: str | Path | None = None,
    ledger_root: str | Path | None = None,
    recorded_at: str | None = None,
    acceptance_receipt: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate, audit and persist one immutable experience record.

    Callers cannot supply a verifier, acceptance environment, clock or
    checkpoint binding. Without a verified durable run binding the record is
    rejected and cannot reach ACCEPTED.
    """
    return _record_experience_candidate_internal(
        candidate,
        repo_root=repo_root,
        ledger_root=ledger_root,
        recorded_at=recorded_at,
        acceptance_receipt=acceptance_receipt,
        checkpoint_binding=None,
    )


def record_run_experience(
    engine_record: Mapping[str, Any],
    *,
    tenant_id: str,
    outcome_ref: str,
    outcome_status: str,
    lesson: str,
    repo_root: str | Path | None = None,
    ledger_root: str | Path | None = None,
    recorded_at: str | None = None,
    topic_keys: Sequence[str] | None = None,
    entity_refs: Sequence[str] | None = None,
    summary: str | None = None,
    model_confidence: float | None = None,
    supersedes: str | None = None,
    synthetic: bool = False,
    evidence_refs: Sequence[str] | None = None,
    run_store: Any | None = None,
    acceptance_receipt: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Bind a verified cognitive run outcome to the governed experience ledger.

    Acceptance verifier, environment and clock come only from the trusted
    acceptance-context resolver; they are not caller inputs.
    """
    if not isinstance(engine_record, Mapping):
        raise ValueError("engine_record_invalid")
    if engine_record.get("schema_version") != ENGINE_SCHEMA_VERSION:
        raise ValueError("engine_record_schema_mismatch")
    if engine_record.get("execution_authority") != "none":
        raise ValueError("engine_record_authority_invalid")
    tenant = _text(tenant_id, "tenant_id", max_length=256)
    durable = engine_record.get("durable_checkpoint")
    if not isinstance(durable, Mapping) or run_store is None:
        raise ValueError("durable_checkpoint_provenance_required")
    if not isinstance(run_store, FileCognitiveRunStore):
        raise ValueError("durable_checkpoint_store_invalid")
    durable_run_id = _text(
        durable.get("cognitive_run_id"),
        "cognitive_run_id",
        max_length=64,
    )
    durable_version = durable.get("checkpoint_version")
    if (
        isinstance(durable_version, bool)
        or not isinstance(durable_version, int)
        or durable_version < 1
    ):
        raise ValueError("durable_checkpoint_provenance_invalid")
    durable_digest = _text(
        durable.get("checkpoint_digest"),
        "checkpoint_digest",
        max_length=64,
    )
    if len(durable_digest) != 64:
        raise ValueError("durable_checkpoint_provenance_invalid")
    loader = getattr(run_store, "load_checkpoint", None)
    try:
        if callable(loader):
            checkpoint = loader(durable_run_id, tenant, durable_version)
        else:
            checkpoint = run_store.load_latest(durable_run_id, tenant)
    except Exception:
        raise ValueError("experience_checkpoint_provenance_invalid") from None
    if not isinstance(checkpoint, Mapping):
        raise ValueError("experience_checkpoint_provenance_invalid")
    if (
        checkpoint.get("schema_version") != "athena.cognitive_checkpoint.v1"
        or checkpoint.get("tenant_id") != tenant
        or checkpoint.get("cognitive_run_id") != durable_run_id
        or checkpoint.get("checkpoint_version") != durable_version
        or checkpoint.get("checkpoint_digest") != durable_digest
    ):
        raise ValueError("experience_checkpoint_provenance_invalid")
    checkpoint_body = {
        key: value for key, value in checkpoint.items()
        if key != "checkpoint_digest"
    }
    if _digest(checkpoint_body) != durable_digest:
        raise ValueError("experience_checkpoint_provenance_invalid")
    stored_record = checkpoint.get("engine_record")
    if not isinstance(stored_record, Mapping):
        raise ValueError("experience_checkpoint_provenance_invalid")
    core_fields = (
        "run_id",
        "run_revision",
        "task_id",
        "objective",
        "status",
        "task_packet",
        "plan",
        "decision",
        "owner_verification_evidence",
        "world_state",
    )
    if _digest({key: engine_record.get(key) for key in core_fields}) != _digest(
        {key: stored_record.get(key) for key in core_fields}
    ):
        raise ValueError("experience_checkpoint_provenance_invalid")
    checkpoint_binding = {
        "verified": True,
        "cognitive_run_id": durable_run_id,
        "tenant_id": tenant,
        "checkpoint_version": durable_version,
        "checkpoint_digest": durable_digest,
        "engine_run_id": stored_record.get("run_id"),
    }
    task_id = _text(engine_record.get("task_id"), "task_id", max_length=256)
    task_packet = engine_record.get("task_packet")
    task_packet = task_packet if isinstance(task_packet, Mapping) else {}
    plan = engine_record.get("plan")
    plan = plan if isinstance(plan, Mapping) else {}
    default_topics = [
        *_string_list(task_packet.get("domain_hints"), "domain_hints"),
        *(
            [task_packet["task_mode"]]
            if isinstance(task_packet.get("task_mode"), str)
            and task_packet["task_mode"].strip()
            else []
        ),
        *(
            [task_packet["task_type"]]
            if isinstance(task_packet.get("task_type"), str)
            and task_packet["task_type"].strip()
            else []
        ),
    ]
    merged_topics = sorted(
        set([*default_topics, *_string_list(topic_keys or [], "topic_keys")])
    )
    world = engine_record.get("world_state")
    world = world if isinstance(world, Mapping) else {}
    default_entities: list[str] = []
    world_entities = world.get("entities")
    if isinstance(world_entities, Sequence) and not isinstance(
        world_entities, (str, bytes)
    ):
        for entity in world_entities:
            if not isinstance(entity, Mapping):
                continue
            entity_ref = entity.get("entity_ref")
            if isinstance(entity_ref, str) and entity_ref.strip():
                default_entities.append(entity_ref.strip())
    beliefs = world.get("beliefs")
    if isinstance(beliefs, Sequence) and not isinstance(beliefs, (str, bytes)):
        for belief in beliefs:
            if not isinstance(belief, Mapping):
                continue
            subject = belief.get("subject_ref")
            if isinstance(subject, str) and subject.strip():
                default_entities.append(subject.strip())
    merged_entities = list(dict.fromkeys([
        *default_entities,
        *_string_list(entity_refs or [], "entity_refs"),
    ]))
    candidate = {
        "tenant_id": tenant,
        "task_id": task_id,
        "task_type": task_packet.get("task_mode") or "planning",
        "objective": engine_record.get("objective") or task_id,
        "lesson": lesson,
        "summary": summary or lesson,
        "plan_digest": plan.get("plan_digest"),
        "selected_option_id": plan.get("selected_option_id"),
        "outcome_ref": outcome_ref,
        "outcome_status": outcome_status,
        "decision": engine_record.get("decision"),
        "evidence_refs": list(evidence_refs or []),
        "entity_refs": merged_entities,
        "topic_keys": merged_topics,
        "model_confidence": model_confidence,
        "reasoning_quality_state": (
            engine_record.get("reasoning_quality") or {}
        ).get("quality_state")
        if isinstance(engine_record.get("reasoning_quality"), Mapping)
        else None,
        "source_cognitive_run_id": durable_run_id,
        "source_engine_run_id": engine_record.get("run_id"),
        "supersedes": supersedes,
        "synthetic": synthetic,
    }
    return _record_experience_candidate_internal(
        candidate,
        repo_root=repo_root,
        ledger_root=ledger_root,
        recorded_at=recorded_at,
        acceptance_receipt=acceptance_receipt,
        checkpoint_binding=checkpoint_binding,
    )
