"""Read-only ATHENA goal/world context over the existing ASTRA Executive owner.

This adapter exposes the canonical ASTRA Executive snapshot
(``empire.astra.executive.v2`` from ``astra_executive.build_executive_snapshot``
and ``runtime/astra/executive_latest.json``) to the ATHENA frontier planning
path. It does not create a goal store, executive, planner, scheduler or
authority plane.

ASTRA goals and world-state observations are normalized into a bounded,
schema-validated context record. The planner may add the ASTRA evidence
references to its grounding scope and use the primary goal as an explicit
alignment requirement. ASTRA observations remain owner-projected runtime
facts, not authenticated evidence and not verified truth; the context never
transfers commercial, payment or execution authority to ATHENA.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
from typing import Any, Mapping, Sequence


SCHEMA_VERSION = "athena.astra_goal_context.v1"
ASTRA_EXECUTIVE_SCHEMA = "empire.astra.executive.v2"
ASTRA_WORLD_SCHEMA = "empire.astra.world_state.v1"
ASTRA_EXECUTIVE_PATH = Path("runtime/astra/executive_latest.json")
REPO_ROOT = Path(__file__).resolve().parent.parent
ASTRA_SOURCE_OWNER = "empire_os.astra_executive.build_executive_snapshot"
ASTRA_GOAL_CONTEXT_SOURCES = ("none", "owners")
ASTRA_EXECUTIVE_EVIDENCE_REF = "runtime:astra:executive_latest"
ASTRA_WORLD_EVIDENCE_REFS = (
    "runtime:revenue_pulse",
    "runtime:predictive_cloud",
    "runtime:opportunity_factory",
    "runtime:next_best_action",
    "runtime:opportunity_factory:quant_review",
)
MAX_SNAPSHOT_BYTES = 4 * 1024 * 1024
MAX_GOALS = 20
MAX_LIST_ITEMS = 100
MAX_MAP_ITEMS = 50
MAX_TEXT = 512
MAX_LONG_TEXT = 4096
GOAL_KEY_PATTERN = re.compile(r"[a-z0-9][a-z0-9_.:-]{0,127}")


def _text(
    value: Any,
    field: str,
    *,
    required: bool = True,
    max_length: int = MAX_TEXT,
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
    if any(ord(char) < 32 for char in cleaned):
        raise ValueError(f"{field}_invalid")
    return cleaned


def _optional_text(value: Any, field: str, max_length: int = MAX_TEXT) -> str | None:
    if value is None:
        return None
    cleaned = _text(value, field, required=False, max_length=max_length)
    return cleaned or None


def _string_list(
    value: Any,
    field: str,
    *,
    max_items: int = MAX_LIST_ITEMS,
    max_length: int = MAX_TEXT,
) -> list[str]:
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
        text = _text(item, field, max_length=max_length)
        if text not in seen:
            seen.add(text)
            cleaned.append(text)
    return cleaned


def _nonnegative_int(value: Any, field: str, *, required: bool = False) -> int | None:
    if value is None:
        if required:
            raise ValueError(f"{field}_required")
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{field}_invalid")
    return value


def _optional_int(value: Any, field: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field}_invalid")
    return value


def _boolean(value: Any, field: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{field}_must_be_boolean")
    return value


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


def _count_map(value: Any, field: str) -> dict[str, int]:
    if value is None:
        return {}
    if not isinstance(value, Mapping):
        raise ValueError(f"{field}_invalid")
    if len(value) > MAX_MAP_ITEMS:
        raise ValueError(f"{field}_limit_exceeded")
    result: dict[str, int] = {}
    for key, item in value.items():
        name = _text(key, f"{field}_key", max_length=128)
        result[name] = _nonnegative_int(item, f"{field}_value", required=True) or 0
    return dict(sorted(result.items()))


def _normalise_goal(raw: Any, index: int) -> dict[str, Any]:
    if not isinstance(raw, Mapping):
        raise ValueError(f"astra_goal_{index}_must_be_an_object")
    key = _text(raw.get("key"), f"astra_goal_{index}_key", max_length=128)
    if GOAL_KEY_PATTERN.fullmatch(key) is None:
        raise ValueError(f"astra_goal_{index}_key_invalid")
    return {
        "key": key,
        "objective": _text(
            raw.get("objective"),
            f"astra_goal_{index}_objective",
            max_length=MAX_LONG_TEXT,
        ),
        "priority": _nonnegative_int(
            raw.get("priority"), f"astra_goal_{index}_priority", required=True
        ),
        "reason": _text(
            raw.get("reason"),
            f"astra_goal_{index}_reason",
            required=False,
            max_length=MAX_LONG_TEXT,
        ),
        "success_condition": _text(
            raw.get("success_condition"),
            f"astra_goal_{index}_success_condition",
            max_length=MAX_LONG_TEXT,
        ),
        "status": _text(
            raw.get("status", "active"),
            f"astra_goal_{index}_status",
            max_length=64,
        ),
        "evidence_refs": _string_list(
            raw.get("evidence_refs", []),
            f"astra_goal_{index}_evidence_refs",
        ),
    }


def _normalise_world_state(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, Mapping):
        raise ValueError("astra_world_state_invalid")
    if raw.get("schema_version") != ASTRA_WORLD_SCHEMA:
        raise ValueError("astra_world_state_schema_mismatch")
    if raw.get("execution_authority") != "none":
        raise ValueError("astra_world_state_authority_invalid")

    recognized = _nonnegative_int(
        raw.get("recognized_revenue_cents"), "astra_world_state_recognized_revenue"
    )
    revenue_known = _boolean(
        raw.get("revenue_state_known"), "astra_world_state_revenue_state_known"
    )
    if revenue_known != (recognized is not None):
        raise ValueError("astra_world_state_revenue_truth_inconsistent")

    north_star_raw = raw.get("revenue_north_star")
    north_star: dict[str, Any] | None = None
    if north_star_raw is not None:
        if not isinstance(north_star_raw, Mapping):
            raise ValueError("astra_world_state_revenue_north_star_invalid")
        north_star = {
            "objective": _optional_text(
                north_star_raw.get("objective"),
                "astra_world_state_revenue_north_star_objective",
                max_length=128,
            ),
            "first_milestone_gbp": _optional_int(
                north_star_raw.get("first_milestone_gbp"),
                "astra_world_state_revenue_north_star_first_milestone",
            ),
            "scale_milestone_gbp": _optional_int(
                north_star_raw.get("scale_milestone_gbp"),
                "astra_world_state_revenue_north_star_scale_milestone",
            ),
            "enterprise_upside": _optional_text(
                north_star_raw.get("enterprise_upside"),
                "astra_world_state_revenue_north_star_upside",
                max_length=128,
            ),
            "terminal_target": _optional_int(
                north_star_raw.get("terminal_target"),
                "astra_world_state_revenue_north_star_terminal_target",
            ),
            "truth_rule": _optional_text(
                north_star_raw.get("truth_rule"),
                "astra_world_state_revenue_north_star_truth_rule",
                max_length=128,
            ),
        }

    return {
        "schema_version": ASTRA_WORLD_SCHEMA,
        "observed_at": _aware_timestamp(
            raw.get("observed_at"), "astra_world_state_observed_at"
        ),
        "recognized_revenue_cents": recognized,
        "realized_gp_cents": _optional_int(
            raw.get("realized_gp_cents"), "astra_world_state_realized_gp"
        ),
        "revenue_state_known": revenue_known,
        "revenue_north_star": north_star,
        "revenue_blocker": _optional_text(
            raw.get("revenue_blocker"), "astra_world_state_revenue_blocker"
        ),
        "pulse_state": _optional_text(
            raw.get("pulse_state"), "astra_world_state_pulse_state"
        ),
        "unavailable_components": _string_list(
            raw.get("unavailable_components", []),
            "astra_world_state_unavailable_components",
            max_length=256,
        ),
        "stale_components": _string_list(
            raw.get("stale_components", []),
            "astra_world_state_stale_components",
            max_length=256,
        ),
        "predictive_cloud_available_component_count": _nonnegative_int(
            raw.get("predictive_cloud_available_component_count"),
            "astra_world_state_available_component_count",
        ),
        "opportunity_count": _nonnegative_int(
            raw.get("opportunity_count", 0),
            "astra_world_state_opportunity_count",
            required=True,
        ),
        "opportunity_stage_counts": _count_map(
            raw.get("opportunity_stage_counts", {}),
            "astra_world_state_opportunity_stage_counts",
        ),
        "validated_opportunity_count": _nonnegative_int(
            raw.get("validated_opportunity_count", 0),
            "astra_world_state_validated_opportunity_count",
            required=True,
        ),
        "next_best_action_count": _nonnegative_int(
            raw.get("next_best_action_count", 0),
            "astra_world_state_next_best_action_count",
            required=True,
        ),
        "founder_gate_count": _nonnegative_int(
            raw.get("founder_gate_count", 0),
            "astra_world_state_founder_gate_count",
            required=True,
        ),
        "waiting_external_count": _nonnegative_int(
            raw.get("waiting_external_count", 0),
            "astra_world_state_waiting_external_count",
            required=True,
        ),
        "quant_decision_packet_available_count": _nonnegative_int(
            raw.get("quant_decision_packet_available_count", 0),
            "astra_world_state_quant_available_count",
            required=True,
        ),
        "quant_decision_packet_unavailable_count": _nonnegative_int(
            raw.get("quant_decision_packet_unavailable_count", 0),
            "astra_world_state_quant_unavailable_count",
            required=True,
        ),
        "quant_missing_field_counts": _count_map(
            raw.get("quant_missing_field_counts", {}),
            "astra_world_state_quant_missing_field_counts",
        ),
    }


def _canonical_digest(payload: Mapping[str, Any]) -> str:
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("utf-8")
    return sha256(encoded).hexdigest()


def _empty_context(
    status: str,
    failure_reason: str,
    *,
    source_ref: str | None,
) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "status": status,
        "failure_reason": failure_reason,
        "source_owner": "empire_os.astra_executive",
        "source_schema": ASTRA_EXECUTIVE_SCHEMA,
        "source_ref": source_ref,
        "snapshot_digest": None,
        "snapshot_generated_at": None,
        "plan_id": None,
        "primary_goal": None,
        "goals": [],
        "goal_count": 0,
        "world_state": None,
        "world_state_schema": ASTRA_WORLD_SCHEMA,
        "world_state_observed_at": None,
        "evidence_refs": [],
        "owner_schema_validated": False,
        "read_only": True,
        "evidence_authenticity_verified": False,
        "authority_transferred": False,
        "execution_authority": "none",
    }


def build_astra_goal_context(
    snapshot: Mapping[str, Any],
    *,
    source_ref: str | None = None,
) -> dict[str, Any]:
    """Validate one ASTRA Executive snapshot and return planning context.

    Structural or authority-invalid snapshots raise ``ValueError`` and fail
    closed. No ASTRA function is invoked and no file is written.
    """
    if not isinstance(snapshot, Mapping):
        raise ValueError("astra_snapshot_invalid")
    if snapshot.get("schema_version") != ASTRA_EXECUTIVE_SCHEMA:
        raise ValueError("astra_snapshot_schema_mismatch")
    if snapshot.get("mode") != "OBSERVE":
        raise ValueError("astra_snapshot_mode_invalid")
    if snapshot.get("execution_authority") != "none":
        raise ValueError("astra_snapshot_authority_invalid")
    if snapshot.get("external_execution_performed") is not False:
        raise ValueError("astra_snapshot_authority_invalid")
    for field in (
        "commercial_authority",
        "payment_authority",
        "revenue_recognition_authority",
    ):
        if field in snapshot and snapshot.get(field) != "none":
            raise ValueError("astra_snapshot_authority_invalid")

    generated_at = _aware_timestamp(
        snapshot.get("generated_at"), "astra_snapshot_generated_at"
    )
    world_state = _normalise_world_state(snapshot.get("world_state"))

    raw_goals = snapshot.get("goals")
    if isinstance(raw_goals, (str, bytes)) or not isinstance(raw_goals, Sequence):
        raise ValueError("astra_goals_must_be_a_sequence")
    if not raw_goals:
        raise ValueError("astra_goals_required")
    if len(raw_goals) > MAX_GOALS:
        raise ValueError("astra_goals_limit_exceeded")
    goals: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    for index, raw in enumerate(raw_goals):
        goal = _normalise_goal(raw, index)
        if goal["key"] in seen_keys:
            raise ValueError("astra_goal_key_duplicate")
        seen_keys.add(goal["key"])
        goals.append(goal)

    raw_primary = snapshot.get("primary_goal")
    if not isinstance(raw_primary, Mapping):
        raise ValueError("astra_primary_goal_required")
    primary = _normalise_goal(raw_primary, 0)
    if primary != goals[0]:
        raise ValueError("astra_primary_goal_mismatch")

    plan_id = _optional_text(
        snapshot.get("plan_id"), "astra_snapshot_plan_id", max_length=128
    )
    if source_ref is not None:
        source_ref_value = _text(
            source_ref, "astra_snapshot_source_ref", max_length=MAX_TEXT
        )
    else:
        source_ref_value = None

    evidence_refs: set[str] = {ASTRA_EXECUTIVE_EVIDENCE_REF}
    evidence_refs.update(ASTRA_WORLD_EVIDENCE_REFS)
    for goal in goals:
        evidence_refs.update(goal["evidence_refs"])

    digest = _canonical_digest(dict(snapshot))
    if source_ref_value is None:
        source_ref_value = f"astra_snapshot#sha256:{digest}"

    return {
        "schema_version": SCHEMA_VERSION,
        "status": "AVAILABLE",
        "failure_reason": None,
        "source_owner": "empire_os.astra_executive",
        "source_schema": ASTRA_EXECUTIVE_SCHEMA,
        "source_ref": source_ref_value,
        "snapshot_digest": digest,
        "snapshot_generated_at": generated_at,
        "plan_id": plan_id,
        "primary_goal": primary,
        "goals": goals,
        "goal_count": len(goals),
        "world_state": world_state,
        "world_state_schema": ASTRA_WORLD_SCHEMA,
        "world_state_observed_at": world_state["observed_at"],
        "evidence_refs": sorted(evidence_refs),
        "owner_schema_validated": True,
        "read_only": True,
        "evidence_authenticity_verified": False,
        "authority_transferred": False,
        "execution_authority": "none",
    }


def load_astra_goal_context(root: Path | None = None) -> dict[str, Any]:
    """Load and validate the canonical ASTRA Executive snapshot read-only.

    Missing, unreadable, oversized, malformed or authority-invalid snapshots
    return an explicit ``UNAVAILABLE``/``INVALID_HOLD`` context. The function
    never raises for owner data problems and never falls back to fabricated
    goals or world state.
    """
    base = REPO_ROOT if root is None else Path(root)
    path = base / ASTRA_EXECUTIVE_PATH
    source_ref = ASTRA_EXECUTIVE_PATH.as_posix()
    try:
        if path.is_symlink() or not path.is_file():
            return _empty_context(
                "UNAVAILABLE",
                "astra_executive_snapshot_unavailable",
                source_ref=source_ref,
            )
        if path.stat().st_size > MAX_SNAPSHOT_BYTES:
            return _empty_context(
                "INVALID_HOLD",
                "astra_executive_snapshot_too_large",
                source_ref=source_ref,
            )
        raw = path.read_bytes()
    except OSError:
        return _empty_context(
            "UNAVAILABLE",
            "astra_executive_snapshot_unavailable",
            source_ref=source_ref,
        )
    file_digest = sha256(raw).hexdigest()
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeError, ValueError):
        return _empty_context(
            "INVALID_HOLD",
            "astra_executive_snapshot_invalid_json",
            source_ref=f"{source_ref}#sha256:{file_digest}",
        )
    if not isinstance(payload, Mapping):
        return _empty_context(
            "INVALID_HOLD",
            "astra_executive_snapshot_invalid",
            source_ref=f"{source_ref}#sha256:{file_digest}",
        )
    try:
        return build_astra_goal_context(
            payload,
            source_ref=f"{source_ref}#sha256:{file_digest}",
        )
    except ValueError as exc:
        return _empty_context(
            "INVALID_HOLD",
            str(exc),
            source_ref=f"{source_ref}#sha256:{file_digest}",
        )


def context_grounding_refs(context: Mapping[str, Any] | None) -> list[str]:
    """Return evidence references only for an available validated context."""
    if not isinstance(context, Mapping):
        return []
    if context.get("status") != "AVAILABLE":
        return []
    refs = context.get("evidence_refs")
    if isinstance(refs, (str, bytes)) or not isinstance(refs, Sequence):
        return []
    return [
        ref for ref in refs
        if isinstance(ref, str) and ref.strip()
    ]


__all__ = [
    "ASTRA_EXECUTIVE_PATH",
    "ASTRA_EXECUTIVE_SCHEMA",
    "ASTRA_GOAL_CONTEXT_SOURCES",
    "ASTRA_SOURCE_OWNER",
    "ASTRA_WORLD_SCHEMA",
    "SCHEMA_VERSION",
    "build_astra_goal_context",
    "context_grounding_refs",
    "load_astra_goal_context",
]
