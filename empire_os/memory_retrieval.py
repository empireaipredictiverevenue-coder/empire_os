"""Read-only ATHENA memory retrieval over existing EmpireOS memory owners.

Composes existing canonical memory owners without creating a new store:

- Economic Memory snapshot (``runtime/economic_memory/latest.json``,
  ``empire.economic_memory.v1``);
- completion task-attempt memory
  (``completion_task_memory.load_attempt_memory``);
- ATHENA verified-experience ledger adapter
  (``experience_memory.load_verified_experiences``), tenant-scoped and
  readable only for accepted, contradiction-free owner-verified outcomes.

All owner formats are transformed into typed memory candidates and every
candidate is re-checked through the existing ``agi_memory.review_memory_item``
contract before it can be returned. Unverified or synthetic
outcome-conditioned memory is never returned, and a caller cannot enable it.

Retrieval is read-only: no memory write, persistence, model call, task,
external action or execution authority occurs. Retrieved items are prior
owner records, not authenticated evidence and not verified facts.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from typing import Any, Mapping, Sequence

from empire_os.agi_memory import MEMORY_TYPES, review_memory_item


SCHEMA_VERSION = "athena.memory_retrieval.v1"
QUERY_SCHEMA_VERSION = "agi_memory_query.v1"
ECONOMIC_MEMORY_SCHEMA = "empire.economic_memory.v1"
COMPLETION_MEMORY_SCHEMA = "empire.completion-task-attempt-memory.v1"
ECONOMIC_MEMORY_PATH = Path("runtime/economic_memory/latest.json")
COMPLETION_MEMORY_SOURCE = "runtime/execution_plane/completion_checkpoints"
REPO_ROOT = Path(__file__).resolve().parent.parent

MAX_ECONOMIC_MEMORY_BYTES = 4 * 1024 * 1024
MAX_QUERY_REFS = 100
MAX_RETURNED_REJECTIONS = 50
MAX_KEY_ITEMS = 100


def _text(value: Any, field: str, *, required: bool = True, max_length: int = 512) -> str:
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


def _string_list(value: Any, field: str, *, max_items: int = MAX_KEY_ITEMS) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise ValueError(f"{field}_must_be_a_sequence")
    if len(value) > max_items:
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


def _aware_timestamp(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field}_required")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError(f"{field}_invalid") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field}_must_be_timezone_aware")
    return parsed.astimezone(timezone.utc).isoformat()


def _validate_query(query: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(query, Mapping):
        raise ValueError("memory_query_must_be_a_mapping")
    if query.get("schema_version") != QUERY_SCHEMA_VERSION:
        raise ValueError("memory_query_schema_mismatch")
    if query.get("retrieval_only") is not True:
        raise ValueError("memory_query_must_be_retrieval_only")
    if query.get("execution_authority") != "none":
        raise ValueError("memory_query_authority_invalid")

    task_id = _text(query.get("task_id"), "memory_query_task_id", max_length=256)
    task_type = _text(query.get("task_type"), "memory_query_task_type", max_length=64)

    raw_types = query.get("memory_types")
    memory_types = _string_list(raw_types, "memory_types")
    if not memory_types:
        raise ValueError("memory_types_required")
    unsupported = [item for item in memory_types if item not in MEMORY_TYPES]
    if unsupported:
        raise ValueError("unsupported_memory_type")

    entity_refs = _string_list(
        query.get("entity_refs", []), "entity_refs", max_items=MAX_QUERY_REFS
    )
    topic_keys = _string_list(
        query.get("topic_keys", []), "topic_keys", max_items=MAX_QUERY_REFS
    )
    max_items = query.get("max_items_per_type")
    if (
        isinstance(max_items, bool)
        or not isinstance(max_items, int)
        or not 1 <= max_items <= 100
    ):
        raise ValueError("max_items_per_type_out_of_range")

    filters = query.get("filters")
    if not isinstance(filters, Mapping):
        raise ValueError("memory_query_filters_invalid")
    if filters.get("include_unverified_outcome_memory") is True:
        raise ValueError("unverified_outcome_memory_not_allowed")
    if filters.get("include_unverified_outcome_memory") is not False:
        raise ValueError("memory_query_filters_invalid")
    if filters.get("outcome_conditioned_requires_verified_outcome") is not True:
        raise ValueError("memory_query_filters_invalid")

    return {
        "task_id": task_id,
        "task_type": task_type,
        "memory_types": memory_types,
        "entity_refs": entity_refs,
        "topic_keys": topic_keys,
        "max_items_per_type": max_items,
    }


def _read_economic_memory(
    root: Path,
) -> tuple[dict[str, Any] | None, str | None, str | None, str | None]:
    """Return (snapshot, digest, failure_reason, failure_status)."""
    path = root / ECONOMIC_MEMORY_PATH
    try:
        if path.is_symlink() or not path.is_file():
            return None, None, "economic_memory_snapshot_unavailable", "UNAVAILABLE"
        if path.stat().st_size > MAX_ECONOMIC_MEMORY_BYTES:
            return None, None, "economic_memory_snapshot_too_large", "INVALID_HOLD"
        raw = path.read_bytes()
    except OSError:
        return None, None, "economic_memory_snapshot_unavailable", "UNAVAILABLE"
    digest = sha256(raw).hexdigest()
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeError, ValueError):
        return None, digest, "economic_memory_snapshot_invalid_json", "INVALID_HOLD"
    if (
        not isinstance(payload, Mapping)
        or payload.get("schema_version") != ECONOMIC_MEMORY_SCHEMA
        or payload.get("execution_authority") != "none"
        or not isinstance(payload.get("department_episodes"), list)
        or not isinstance(payload.get("outcome_conditioned_memories"), list)
    ):
        return None, digest, "economic_memory_snapshot_schema_invalid", "INVALID_HOLD"
    return dict(payload), digest, None, None


def _clean_list(value: Any) -> list[str]:
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        return []
    return list(
        dict.fromkeys(
            str(item).strip()
            for item in value
            if isinstance(item, str) and item.strip()
        )
    )


def _economic_candidates(
    snapshot: Mapping[str, Any], digest: str
) -> list[dict[str, Any]]:
    source_ref = (
        f"runtime/economic_memory/latest.json#sha256:{digest}"
    )
    candidates: list[dict[str, Any]] = []
    for row in snapshot.get("department_episodes", []):
        if not isinstance(row, Mapping):
            continue
        work_id = _text(row.get("work_id"), "work_id", required=False, max_length=256)
        topic_keys = _clean_list(
            [
                row.get("plan_id"),
                row.get("goal_key"),
                row.get("target_component"),
                row.get("action"),
                *(row.get("department_keys") or []),
            ]
        )
        candidates.append({
            "owner": "economic_memory",
            "source_ref": source_ref,
            "source_snapshot_sha256": digest,
            "tenant_id": row.get("tenant_id") if isinstance(row.get("tenant_id"), str) else None,
            "entity_refs": [work_id] if work_id else [],
            "topic_keys": topic_keys,
            "raw": {
                "memory_type": "episodic",
                "ref": _text(row.get("ref"), "ref", required=False, max_length=512),
                "evidence_refs": _clean_list(row.get("evidence_refs")),
                "verified_outcome": False,
                "synthetic": False,
            },
            "metadata": {
                "work_id": work_id or None,
                "plan_id": _text(row.get("plan_id"), "plan_id", required=False, max_length=256) or None,
                "step_id": _text(row.get("step_id"), "step_id", required=False, max_length=256) or None,
                "goal_key": _text(row.get("goal_key"), "goal_key", required=False, max_length=256) or None,
                "department_keys": _clean_list(row.get("department_keys")),
                "target_component": _text(row.get("target_component"), "target_component", required=False, max_length=256) or None,
                "action": _text(row.get("action"), "action", required=False, max_length=256) or None,
                "status": _text(row.get("status"), "status", required=False, max_length=64) or None,
                "department_done_is_verified_outcome": False,
            },
        })
    for row in snapshot.get("outcome_conditioned_memories", []):
        if not isinstance(row, Mapping):
            continue
        entity_id = _text(row.get("entity_id"), "entity_id", required=False, max_length=256)
        topic_keys = _clean_list([
            row.get("label_kind"),
            row.get("conversion_outcome"),
        ])
        label_value = row.get("label_value")
        if isinstance(label_value, bool):
            label_value = None
        candidates.append({
            "owner": "economic_memory",
            "source_ref": source_ref,
            "source_snapshot_sha256": digest,
            "tenant_id": row.get("tenant_id") if isinstance(row.get("tenant_id"), str) else None,
            "entity_refs": [entity_id] if entity_id else [],
            "topic_keys": topic_keys,
            "raw": {
                "memory_type": "outcome_conditioned",
                "ref": _text(row.get("ref"), "ref", required=False, max_length=512),
                "evidence_refs": _clean_list(row.get("evidence_refs")),
                "verified_outcome": row.get("verified_outcome") is True,
                "outcome_ref": _text(
                    row.get("outcome_ref"), "outcome_ref", required=False, max_length=512
                ) or None,
                "synthetic": row.get("synthetic") is True,
            },
            "metadata": {
                "entity_id": entity_id or None,
                "label_kind": _text(row.get("label_kind"), "label_kind", required=False, max_length=128) or None,
                "label_value": label_value if isinstance(label_value, (int, float)) else None,
                "conversion_outcome": _text(row.get("conversion_outcome"), "conversion_outcome", required=False, max_length=128) or None,
            },
        })
    return candidates


def _completion_candidates(
    root: Path,
) -> tuple[list[dict[str, Any]], str, str | None]:
    """Return (candidates, status, reason)."""
    try:
        from empire_os.completion_task_memory import load_attempt_memory
        state = load_attempt_memory(root)
    except (ImportError, OSError, ValueError, TypeError):
        return [], "UNAVAILABLE", "completion_memory_unavailable"
    if not isinstance(state, Mapping):
        return [], "INVALID_HOLD", "completion_memory_invalid"
    if state.get("status") != "AVAILABLE":
        reason = state.get("reason")
        return (
            [],
            "INVALID_HOLD",
            str(reason) if isinstance(reason, str) and reason else "completion_memory_unavailable",
        )
    if state.get("schema_version") != COMPLETION_MEMORY_SCHEMA:
        return [], "INVALID_HOLD", "completion_memory_schema_invalid"
    latest = state.get("latest_by_task")
    if not isinstance(latest, Mapping):
        return [], "INVALID_HOLD", "completion_memory_schema_invalid"

    candidates: list[dict[str, Any]] = []
    for sort_key in sorted(latest, key=str):
        row = latest[sort_key]
        if not isinstance(row, Mapping):
            continue
        attempt_id = _text(row.get("attempt_id"), "attempt_id", required=False, max_length=64)
        task_key = _text(row.get("task_key"), "task_key", required=False, max_length=64) or str(sort_key)
        attempt_state = _text(row.get("attempt_state"), "attempt_state", required=False, max_length=64)
        owner = _text(row.get("owner"), "owner", required=False, max_length=64)
        blocker = _text(row.get("blocker"), "blocker", required=False, max_length=128)
        commit = _text(row.get("commit"), "commit", required=False, max_length=64)
        topic_keys = _clean_list([attempt_state, owner, blocker])
        candidates.append({
            "owner": "completion_task_memory",
            "source_ref": COMPLETION_MEMORY_SOURCE,
            "source_snapshot_sha256": None,
            "tenant_id": None,
            "entity_refs": [task_key] if task_key else [],
            "topic_keys": topic_keys,
            "raw": {
                "memory_type": "episodic",
                "ref": f"completion_attempt:{attempt_id}" if attempt_id else "",
                "evidence_refs": _clean_list(row.get("evidence_refs")),
                "verified_outcome": False,
                "synthetic": False,
            },
            "metadata": {
                "task_key": task_key or None,
                "attempt_id": attempt_id or None,
                "attempt_state": attempt_state or None,
                "owner": owner or None,
                "commit": commit or None,
                "blocker": blocker or None,
                "recorded_at": _text(
                    row.get("recorded_at"), "recorded_at", required=False, max_length=64
                ) or None,
            },
        })
    return candidates, "AVAILABLE", None


def _casefold_set(values: Sequence[str]) -> set[str]:
    return {item.casefold() for item in values if isinstance(item, str) and item.strip()}


def _matches_filters(
    candidate: Mapping[str, Any],
    query: Mapping[str, Any],
) -> bool:
    if candidate["raw"]["memory_type"] not in query["memory_types"]:
        return False
    if query["entity_refs"]:
        if not (
            _casefold_set(candidate["entity_refs"])
            & _casefold_set(query["entity_refs"])
        ):
            return False
    if query["topic_keys"]:
        if not (
            _casefold_set(candidate["topic_keys"])
            & _casefold_set(query["topic_keys"])
        ):
            return False
    return True


def retrieve_memory(
    query: Mapping[str, Any],
    *,
    repo_root: str | Path | None = None,
    tenant_id: str | None = None,
    retrieved_at: str | None = None,
    allow_test_acceptance: bool = False,
) -> dict[str, Any]:
    """Retrieve validated memory items from existing owners, read-only.

    Test-only acceptance records are excluded by default. ``allow_test_acceptance``
    is an explicit labeled test/dev switch and is never set by production callers.
    """
    validated = _validate_query(query)
    scope_tenant = (
        None
        if tenant_id is None
        else _text(tenant_id, "tenant_id", max_length=256)
    )
    timestamp = (
        _aware_timestamp(retrieved_at, "retrieved_at")
        if retrieved_at is not None
        else datetime.now(timezone.utc).isoformat()
    )
    root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT

    owner_rows: list[dict[str, Any]] = []
    accepted: list[dict[str, Any]] = []
    rejections: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    rejected_count = 0

    def collect(
        owner: str,
        source_ref: str,
        status: str,
        reason: str | None,
        candidates: Sequence[Mapping[str, Any]],
    ) -> None:
        nonlocal rejected_count
        considered = 0
        accepted_here = 0
        rejected_here = 0
        for candidate in candidates:
            if scope_tenant is not None and candidate.get("tenant_id") != scope_tenant:
                continue
            if not _matches_filters(candidate, validated):
                continue
            considered += 1
            pre_blockers = [
                str(item)
                for item in (candidate.get("pre_review_blockers") or [])
                if str(item).strip()
            ]
            if pre_blockers:
                review = {
                    "accepted_for_retrieval": False,
                    "blockers": pre_blockers,
                }
            else:
                review = review_memory_item(candidate["raw"])
            if review.get("accepted_for_retrieval") is not True:
                rejected_here += 1
                rejected_count += 1
                if len(rejections) < MAX_RETURNED_REJECTIONS:
                    rejections.append({
                        "owner": owner,
                        "ref": candidate["raw"].get("ref") or None,
                        "memory_type": candidate["raw"].get("memory_type"),
                        "blockers": list(review.get("blockers") or []),
                    })
                continue
            accepted_here += 1
            item = {
                **candidate["raw"],
                "accepted_for_retrieval": True,
                "blockers": [],
                "owner": owner,
                "source_ref": source_ref,
                "source_snapshot_sha256": candidate.get("source_snapshot_sha256"),
                "tenant_id": candidate.get("tenant_id"),
                "entity_refs": list(candidate["entity_refs"]),
                "topic_keys": list(candidate["topic_keys"]),
                "metadata": dict(candidate["metadata"]),
                "evidence_authenticity_verified": False,
                "execution_authority": "none",
            }
            accepted.append(item)
        owner_rows.append({
            "owner": owner,
            "status": status,
            "reason": reason,
            "source_ref": source_ref,
            "candidate_count": considered,
            "accepted_count": accepted_here,
            "rejected_count": rejected_here,
        })

    snapshot, digest, economic_reason, economic_status = _read_economic_memory(root)
    if snapshot is not None and digest is not None:
        collect(
            "economic_memory",
            f"runtime/economic_memory/latest.json#sha256:{digest}",
            "AVAILABLE",
            None,
            _economic_candidates(snapshot, digest),
        )
    else:
        collect(
            "economic_memory",
            "runtime/economic_memory/latest.json",
            economic_status or "UNAVAILABLE",
            economic_reason,
            (),
        )

    completion_candidates, completion_status, completion_reason = (
        _completion_candidates(root)
    )
    collect(
        "completion_task_memory",
        COMPLETION_MEMORY_SOURCE,
        completion_status,
        completion_reason,
        completion_candidates,
    )

    try:
        from empire_os.experience_memory import (
            LEDGER_SOURCE as EXPERIENCE_LEDGER_SOURCE,
            load_verified_experiences,
        )
        experience_state = load_verified_experiences(
            root,
            tenant_id=scope_tenant,
            allow_test_acceptance=bool(allow_test_acceptance),
        )
    except (ImportError, OSError, ValueError, TypeError):
        experience_state = {
            "status": "INVALID_HOLD",
            "reason": "verified_experience_ledger_unavailable",
            "candidates": [],
            "conflicts": [],
        }
        EXPERIENCE_LEDGER_SOURCE = "runtime/athena/verified_experience"
    if experience_state.get("status") == "AVAILABLE":
        conflicts.extend(list(experience_state.get("conflicts") or []))
        collect(
            "athena_verified_experience",
            EXPERIENCE_LEDGER_SOURCE,
            "AVAILABLE",
            None,
            experience_state.get("candidates") or (),
        )
    else:
        collect(
            "athena_verified_experience",
            EXPERIENCE_LEDGER_SOURCE,
            str(experience_state.get("status") or "UNAVAILABLE"),
            experience_state.get("reason"),
            (),
        )

    accepted.sort(
        key=lambda item: (
            str(item["memory_type"]),
            str(item["owner"]),
            str(item["ref"]),
        )
    )
    returned: list[dict[str, Any]] = []
    counts_by_type: dict[str, int] = {}
    truncated_count = 0
    for item in accepted:
        memory_type = str(item["memory_type"])
        if counts_by_type.get(memory_type, 0) >= validated["max_items_per_type"]:
            truncated_count += 1
            continue
        counts_by_type[memory_type] = counts_by_type.get(memory_type, 0) + 1
        returned.append(item)

    return {
        "schema_version": SCHEMA_VERSION,
        "retrieved_at": timestamp,
        "task_id": validated["task_id"],
        "tenant_id": scope_tenant,
        "tenant_filter_applied": scope_tenant is not None,
        "test_acceptance_included": bool(allow_test_acceptance),
        "memory_query": {
            "schema_version": QUERY_SCHEMA_VERSION,
            "task_id": validated["task_id"],
            "task_type": validated["task_type"],
            "memory_types": list(validated["memory_types"]),
            "entity_refs": list(validated["entity_refs"]),
            "topic_keys": list(validated["topic_keys"]),
            "max_items_per_type": validated["max_items_per_type"],
            "filters": {
                "outcome_conditioned_requires_verified_outcome": True,
                "include_unverified_outcome_memory": False,
            },
            "retrieval_only": True,
            "execution_authority": "none",
        },
        "owners": owner_rows,
        "owners_queried": [row["owner"] for row in owner_rows],
        "items": returned,
        "item_count": len(returned),
        "returned_count": len(returned),
        "accepted_count": len(accepted),
        "candidate_count": sum(row["candidate_count"] for row in owner_rows),
        "rejected_count": rejected_count,
        "truncated_count": truncated_count,
        "counts_by_type": counts_by_type,
        "rejections": rejections,
        "conflicts": conflicts,
        "retrieval_only": True,
        "evidence_authenticity_verified": False,
        "retrieved_items_are_verified_facts": False,
        "memory_write_performed": False,
        "persistence_performed": False,
        "external_actions_performed": False,
        "model_inference_performed": False,
        "execution_authority": "none",
    }
