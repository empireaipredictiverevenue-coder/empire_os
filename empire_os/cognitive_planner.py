"""Deterministic deliberative planner and headless cognitive-cycle preview.

This module closes the ATHENA planning gap without creating a second runtime or
authority plane. It composes existing owners:

- ``agi_control_plane`` frontier task intake packet (``empire_frontier_task.v1``);
- ``cognitive_fusion`` -> ``cognitive_world_state`` temporal projection;
- ``agi_capabilities.review_capability_request`` policy-facing capability review;
- ``agi_memory.build_memory_query`` typed memory retrieval contract.

The planner validates candidate plan options (evidence grounding, dependency
order, acceptance criteria, requested artifacts, specialist resolution, world
conditions, capability/authority constraints), ranks eligible options with a
transparent deterministic rule and returns an auditable plan preview.

It performs no model inference, tool execution, task scheduling, memory
persistence or external action. A selected plan is only
``READY_FOR_INDEPENDENT_REVIEW``; ``execution_authority`` is always ``none``.
World-state beliefs remain supported hypotheses, never verified facts. Caller
supplied specialist availability and capability grants are explicitly marked
as unauthenticated; WARDEN/Governor and Founder gates remain the authority
owners.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
from math import isfinite
import re
from typing import Any, Mapping, Sequence

from empire_os.agi_capabilities import review_capability_request
from empire_os.agi_control_plane import (
    AUTHORITY_MODES,
    SIDE_EFFECT_CLASSES,
    fuse_multimodal_perception_evidence,
)
from empire_os.agi_memory import build_memory_query
from empire_os.astra_goal_context import (
    ASTRA_GOAL_CONTEXT_SOURCES,
    context_grounding_refs,
    load_astra_goal_context,
)
from empire_os.memory_retrieval import retrieve_memory
from empire_os.specialist_resolution import resolve_specialist_disciplines
from empire_os.cognitive_world_state import (
    SCHEMA_VERSION as WORLD_STATE_SCHEMA_VERSION,
    build_cognitive_world_state,
)


SCHEMA_VERSION = "athena.deliberative_plan.v1"
CYCLE_SCHEMA_VERSION = "athena.cognitive_cycle.v1"
TASK_SCHEMA_VERSION = "empire_frontier_task.v1"
FUSION_SCHEMA_VERSION = "athena.cognitive_fusion.v1"

AUTHORITY_ORDER = {
    "OBSERVE": 0,
    "ASSIST": 1,
    "GUARDED_EXECUTE": 2,
}

MAX_OPTIONS = 50
MAX_STEPS_PER_OPTION = 50
MAX_ITEMS = 100
MAX_EVIDENCE_REFS = 200
MAX_CONDITIONS = 20
MAX_SPECIALISTS = 100
MAX_GRANTS = 50
MAX_GOALS = 20
MAX_OBSERVATIONS = 500

SELECTION_POLICY = "transparent_lexicographic_reversibility_first_not_optimal"
MISSING_VALUE_POLICY = "unknown_risk_value_and_cost_rank_after_known_values"
SPECIALIST_SOURCES = ("caller_supplied", "owners")
MEMORY_SOURCES = ("query_only", "owners")
TASK_KEY_PATTERN = re.compile(r"task_[0-9a-f]{24}")


def _text(value: Any, field: str, *, required: bool = True, max_length: int = 2048) -> str:
    if not isinstance(value, str):
        if not required and value is None:
            return ""
        raise ValueError(f"{field}_invalid")
    cleaned = value.strip()
    if required and not cleaned:
        raise ValueError(f"{field}_required")
    if len(cleaned) > max_length:
        raise ValueError(f"{field}_too_long")
    return cleaned


def _string_list(
    value: Any,
    field: str,
    *,
    max_items: int = MAX_ITEMS,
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
        text = item.strip()
        if not text:
            continue
        if text in seen:
            continue
        seen.add(text)
        cleaned.append(text)
    return cleaned


def _optional_number(
    value: Any,
    field: str,
    *,
    minimum: float = 0.0,
    maximum: float | None = None,
) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field}_invalid")
    number = float(value)
    if not isfinite(number):
        raise ValueError(f"{field}_invalid")
    if number < minimum:
        raise ValueError(f"{field}_out_of_range")
    if maximum is not None and number > maximum:
        raise ValueError(f"{field}_out_of_range")
    return number


def _optional_unit_score(value: Any, field: str) -> float | None:
    return _optional_number(value, field, minimum=0.0, maximum=1.0)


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


def _validate_task_packet(task_packet: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(task_packet, Mapping):
        raise ValueError("task_packet_must_be_a_mapping")
    if task_packet.get("schema_version") != TASK_SCHEMA_VERSION:
        raise ValueError("task_packet_schema_mismatch")
    if (
        task_packet.get("execution_authority") != "none"
        or task_packet.get("execution_performed") is not False
    ):
        raise ValueError("task_packet_authority_contract_invalid")

    interface = task_packet.get("sensory_cognitive_interface", {})
    if not isinstance(interface, Mapping):
        raise ValueError("task_sensory_interface_invalid")

    task_id = _text(task_packet.get("task_id"), "task_id", max_length=256)
    objective = _text(task_packet.get("objective"), "objective")
    task_mode = _text(task_packet.get("task_mode"), "task_mode", max_length=64).lower()
    problem_source = _text(
        task_packet.get("problem_source"), "problem_source", max_length=64
    ).lower()
    evidence_refs = _string_list(
        task_packet.get("evidence_refs", []), "evidence_refs", max_items=MAX_EVIDENCE_REFS
    )
    data_refs = _string_list(
        task_packet.get("data_refs", []), "data_refs", max_items=MAX_EVIDENCE_REFS
    )
    sensory_refs = _string_list(
        interface.get("sensory_evidence_refs", []),
        "sensory_evidence_refs",
        max_items=MAX_EVIDENCE_REFS,
    )
    acceptance_criteria = _string_list(
        task_packet.get("acceptance_criteria", []),
        "acceptance_criteria",
        max_items=MAX_ITEMS,
    )
    requested_artifacts = _string_list(
        task_packet.get("requested_artifacts", []),
        "requested_artifacts",
        max_items=MAX_ITEMS,
    )
    requested_specialists = _string_list(
        task_packet.get("requested_specialist_disciplines", []),
        "requested_specialist_disciplines",
        max_items=MAX_ITEMS,
    )
    constraints = _string_list(
        task_packet.get("constraints", []), "constraints", max_items=MAX_ITEMS
    )
    domain_hints = _string_list(
        task_packet.get("domain_hints", []), "domain_hints", max_items=MAX_ITEMS
    )
    return {
        "task_id": task_id,
        "objective": objective,
        "task_mode": task_mode,
        "problem_source": problem_source,
        "evidence_refs": evidence_refs,
        "data_refs": data_refs,
        "sensory_evidence_refs": sensory_refs,
        "acceptance_criteria": acceptance_criteria,
        "requested_artifacts": requested_artifacts,
        "requested_specialist_disciplines": requested_specialists,
        "constraints": constraints,
        "domain_hints": domain_hints,
        "grounding_evidence_refs": sorted(
            set(evidence_refs) | set(data_refs) | set(sensory_refs)
        ),
    }


def _validate_world_state(world_state: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(world_state, Mapping):
        raise ValueError("world_state_must_be_a_mapping")
    if world_state.get("schema_version") != WORLD_STATE_SCHEMA_VERSION:
        raise ValueError("world_state_schema_mismatch")
    if (
        world_state.get("execution_authority") != "none"
        or world_state.get("persistence_performed") is not False
    ):
        raise ValueError("world_state_authority_invalid")
    state = world_state.get("state")
    if state not in {"EVIDENCE_PRESENT", "UNKNOWN"}:
        raise ValueError("world_state_state_invalid")

    entities = world_state.get("entities")
    if isinstance(entities, (str, bytes)) or not isinstance(entities, Sequence):
        raise ValueError("world_state_entities_invalid")
    if len(entities) > 5000:
        raise ValueError("world_state_entities_limit_exceeded")
    conflicts = world_state.get("conflicts")
    if isinstance(conflicts, (str, bytes)) or not isinstance(conflicts, Sequence):
        raise ValueError("world_state_conflicts_invalid")
    if len(conflicts) > 1000:
        raise ValueError("world_state_conflicts_limit_exceeded")

    beliefs: list[dict[str, Any]] = []
    evidence_refs: set[str] = set()
    for entity in entities:
        if not isinstance(entity, Mapping):
            raise ValueError("world_state_entity_invalid")
        claims = entity.get("claims")
        if isinstance(claims, (str, bytes)) or not isinstance(claims, Sequence):
            raise ValueError("world_state_entity_claims_invalid")
        for claim in claims:
            if not isinstance(claim, Mapping):
                raise ValueError("world_state_claim_invalid")
            subject_ref = _text(claim.get("subject_ref"), "world_claim_subject_ref")
            predicate = _text(
                claim.get("predicate"), "world_claim_predicate", max_length=256
            ).lower()
            value = _text(claim.get("value"), "world_claim_value")
            if claim.get("epistemic_status") != "SUPPORTED_HYPOTHESIS":
                raise ValueError("world_claim_epistemic_status_invalid")
            support_score = _optional_number(
                claim.get("support_score"),
                "world_claim_support_score",
                minimum=0.0,
                maximum=1.0,
            )
            if support_score is None:
                raise ValueError("world_claim_support_score_invalid")
            independent_sources = claim.get("independent_source_count")
            if (
                isinstance(independent_sources, bool)
                or not isinstance(independent_sources, int)
                or independent_sources < 0
            ):
                raise ValueError("world_claim_independent_source_count_invalid")
            refs = _string_list(
                claim.get("evidence_refs", []),
                "world_claim_evidence_refs",
                max_items=MAX_EVIDENCE_REFS,
            )
            evidence_refs.update(refs)
            beliefs.append({
                "subject_ref": subject_ref,
                "predicate": predicate,
                "value": value,
                "support_score": support_score,
                "independent_source_count": independent_sources,
                "epistemic_status": "SUPPORTED_HYPOTHESIS",
                "evidence_refs": refs,
            })

    conflict_rows: list[dict[str, str]] = []
    for conflict in conflicts:
        if not isinstance(conflict, Mapping):
            raise ValueError("world_state_conflict_invalid")
        conflict_rows.append({
            "subject_ref": _text(conflict.get("subject_ref"), "conflict_subject_ref"),
            "predicate": _text(
                conflict.get("predicate"), "conflict_predicate", max_length=256
            ).lower(),
        })

    generated_at = world_state.get("generated_at")
    source_evaluated_at = world_state.get("source_evaluated_at")
    coverage = world_state.get("coverage")
    coverage = dict(coverage) if isinstance(coverage, Mapping) else {}
    return {
        "beliefs": beliefs,
        "conflicts": conflict_rows,
        "evidence_refs": evidence_refs,
        "state": state,
        "generated_at": generated_at,
        "source_evaluated_at": source_evaluated_at,
        "coverage": coverage,
        "world_state_ref": (
            f"{WORLD_STATE_SCHEMA_VERSION}:{generated_at}"
            if isinstance(generated_at, str) and generated_at
            else None
        ),
    }


def _validate_fusion_result(fusion_result: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(fusion_result, Mapping):
        raise ValueError("fusion_result_must_be_a_mapping")
    if fusion_result.get("schema_version") != FUSION_SCHEMA_VERSION:
        raise ValueError("fusion_schema_mismatch")
    if fusion_result.get("execution_authority") != "none":
        raise ValueError("fusion_execution_authority_not_none")
    if fusion_result.get("external_actions_performed") is not False:
        raise ValueError("fusion_external_action_state_invalid")
    evaluated_at = _aware_timestamp(fusion_result.get("evaluated_at"), "fusion_evaluated_at")
    beliefs = fusion_result.get("beliefs", [])
    if isinstance(beliefs, (str, bytes)) or not isinstance(beliefs, Sequence):
        raise ValueError("fusion_beliefs_invalid")
    belief_summaries = []
    for belief in beliefs:
        if not isinstance(belief, Mapping):
            raise ValueError("fusion_belief_invalid")
        refs = _string_list(
            belief.get("evidence_refs", []),
            "fusion_belief_evidence_refs",
            max_items=MAX_EVIDENCE_REFS,
        )
        belief_summaries.append({
            "subject_ref": belief.get("subject_ref"),
            "predicate": belief.get("predicate"),
            "value": belief.get("value"),
            "support_score": belief.get("support_score"),
            "independent_source_count": belief.get("independent_source_count"),
            "epistemic_status": belief.get("epistemic_status"),
            "evidence_refs": refs,
        })
    conflicts = fusion_result.get("conflicts", [])
    risks = fusion_result.get("risk_assessments", [])
    requests = fusion_result.get("requested_observations", [])
    for rows, field in (
        (conflicts, "fusion_conflicts"),
        (risks, "fusion_risk_assessments"),
        (requests, "fusion_requested_observations"),
    ):
        if isinstance(rows, (str, bytes)) or not isinstance(rows, Sequence):
            raise ValueError(f"{field}_invalid")
    return {
        "evaluated_at": evaluated_at,
        "evidence_count": int(fusion_result.get("evidence_count", len(beliefs))),
        "belief_count": len(belief_summaries),
        "conflict_count": len(conflicts),
        "risk_cue_count": len(risks),
        "requested_observation_count": len(requests),
        "beliefs": belief_summaries,
        "calibration_warning": fusion_result.get("calibration_warning"),
    }


def _normalise_specialists(
    available_specialists: Sequence[Mapping[str, Any]],
) -> tuple[dict[str, dict[str, Any]], set[str]]:
    if isinstance(available_specialists, (str, bytes)) or not isinstance(
        available_specialists, Sequence
    ):
        raise ValueError("available_specialists_must_be_a_sequence")
    if len(available_specialists) > MAX_SPECIALISTS:
        raise ValueError("available_specialists_limit_exceeded")
    resolved: dict[str, dict[str, Any]] = {}
    declared_unavailable: set[str] = set()
    for row in available_specialists:
        if not isinstance(row, Mapping):
            raise ValueError("specialist_entry_must_be_an_object")
        discipline = _text(row.get("discipline"), "specialist_discipline", max_length=256)
        key = discipline.casefold()
        if key in resolved or key in declared_unavailable:
            raise ValueError("duplicate_specialist_discipline")
        available = row.get("available")
        if not isinstance(available, bool):
            raise ValueError("specialist_available_must_be_boolean")
        if available:
            owner = _text(row.get("owner"), "specialist_owner", max_length=256)
            evidence_ref = _text(
                row.get("evidence_ref"), "specialist_evidence_ref", max_length=2048
            )
            resolved[key] = {
                "discipline": discipline,
                "status": "RESOLVED_CALLER_SUPPLIED",
                "owner": owner,
                "evidence_ref": evidence_ref,
                "authenticated": False,
            }
        else:
            declared_unavailable.add(key)
    return resolved, declared_unavailable


def _owner_specialist_maps(
    resolution: Mapping[str, Any],
) -> tuple[dict[str, dict[str, Any]], set[str], dict[str, str]]:
    if (
        not isinstance(resolution, Mapping)
        or resolution.get("schema_version") != "athena.specialist_resolution.v1"
    ):
        raise ValueError("specialist_resolution_schema_mismatch")
    if (
        resolution.get("execution_authority") != "none"
        or resolution.get("specialist_availability_authenticated") is not False
    ):
        raise ValueError("specialist_resolution_authority_invalid")
    entries = resolution.get("specialists")
    if isinstance(entries, (str, bytes)) or not isinstance(entries, Sequence):
        raise ValueError("specialist_resolution_entries_invalid")
    if len(entries) > MAX_SPECIALISTS:
        raise ValueError("specialist_resolution_limit_exceeded")
    resolved: dict[str, dict[str, Any]] = {}
    declared_unavailable: set[str] = set()
    unresolved_reasons: dict[str, str] = {}
    for entry in entries:
        if not isinstance(entry, Mapping):
            raise ValueError("specialist_resolution_entry_invalid")
        discipline = _text(
            entry.get("discipline"), "specialist_discipline", max_length=256
        )
        key = discipline.casefold()
        if key in resolved or key in declared_unavailable:
            raise ValueError("duplicate_specialist_discipline")
        status = entry.get("resolution_status")
        if status == "RESOLVED":
            source = entry.get("resolution_source")
            if source not in {"skillforge", "agent_tool_execution_plane"}:
                raise ValueError("specialist_resolution_source_invalid")
            if (
                entry.get("owner_record_verified") is not True
                or entry.get("agent_identity_authenticated") is not False
                or entry.get("execution_authority") != "none"
            ):
                raise ValueError("specialist_resolution_contract_invalid")
            owner = _text(
                entry.get("owner"), "specialist_owner", max_length=256
            )
            evidence_ref = _text(
                entry.get("evidence_ref"),
                "specialist_evidence_ref",
                max_length=2048,
            )
            resolved[key] = {
                "discipline": discipline,
                "status": (
                    "RESOLVED_OWNER_DECLARED_SKILLFORGE"
                    if source == "skillforge"
                    else "RESOLVED_OWNER_DECLARED_EXECUTION_PLANE"
                ),
                "owner": owner,
                "evidence_ref": evidence_ref,
                "authenticated": False,
                "owner_record_verified": True,
                "resolution_source": source,
                "resolution_kind": entry.get("resolution_kind"),
                "agent_identity_authenticated": False,
                "execution_authority": "none",
            }
        elif status == "NOT_RESOLVED":
            declared_unavailable.add(key)
            reason = entry.get("reason")
            unresolved_reasons[key] = (
                f"owner_resolution_failed:{reason.strip()}"
                if isinstance(reason, str) and reason.strip()
                else "owner_resolution_failed"
            )
        else:
            raise ValueError("specialist_resolution_status_invalid")
    return resolved, declared_unavailable, unresolved_reasons


def _normalise_verification_target(raw: Any) -> dict[str, Any] | None:
    if raw is None:
        return None
    if not isinstance(raw, Mapping):
        raise ValueError("verification_target_must_be_an_object")
    kind = _text(
        raw.get("kind"), "verification_target_kind", max_length=64
    ).lower()
    if kind == "repository_candidate":
        proposal_branch = _text(
            raw.get("proposal_branch"),
            "verification_proposal_branch",
            max_length=200,
        )
        if (
            proposal_branch.startswith("-")
            or ".." in proposal_branch
            or any(ch.isspace() for ch in proposal_branch)
        ):
            raise ValueError("verification_proposal_branch_invalid")
        allowed_paths = _string_list(
            raw.get("allowed_paths", []),
            "verification_allowed_paths",
            max_items=50,
        )
        required_tests = _string_list(
            raw.get("required_tests", []),
            "verification_required_tests",
            max_items=50,
        )
        if not allowed_paths:
            raise ValueError("verification_allowed_paths_required")
        if not required_tests:
            raise ValueError("verification_required_tests_required")
        for path in allowed_paths:
            normalised = path.replace("\\", "/")
            parts = normalised.split("/")
            if (
                normalised.startswith("/")
                or len(normalised) > 300
                or any(part in {"", ".", ".."} for part in parts)
                or ":" in parts[0]
            ):
                raise ValueError("verification_allowed_path_invalid")
        for test in required_tests:
            normalised = test.replace("\\", "/")
            parts = normalised.split("/")
            if (
                not normalised.startswith("tests/")
                or len(normalised) > 300
                or any(part in {"", ".", ".."} for part in parts)
            ):
                raise ValueError("verification_test_path_invalid")
        ai_behavior_change = raw.get("ai_behavior_change", False)
        if not isinstance(ai_behavior_change, bool):
            raise ValueError("verification_ai_behavior_change_must_be_boolean")
        normalised = {
            "kind": kind,
            "proposal_branch": proposal_branch,
            "allowed_paths": allowed_paths,
            "required_tests": required_tests,
            "ai_behavior_change": ai_behavior_change,
        }
        agentos_work_id = raw.get("agentos_work_id")
        base_branch = raw.get("base_branch")
        if agentos_work_id is not None or base_branch is not None:
            work_id = _text(
                agentos_work_id,
                "verification_agentos_work_id",
                max_length=128,
            )
            if any(not (char.isalnum() or char in "_-") for char in work_id):
                raise ValueError("verification_agentos_work_id_invalid")
            base = _text(
                base_branch,
                "verification_base_branch",
                max_length=200,
            )
            if (
                base.startswith("/")
                or base.endswith("/")
                or ".." in base
                or any(ch.isspace() for ch in base)
            ):
                raise ValueError("verification_base_branch_invalid")
            normalised["agentos_work_id"] = work_id
            normalised["base_branch"] = base
        return normalised
    if kind == "completion_task":
        task_key = _text(
            raw.get("task_key"), "verification_task_key", max_length=64
        )
        if TASK_KEY_PATTERN.fullmatch(task_key) is None:
            raise ValueError("verification_task_key_invalid")
        return {"kind": kind, "task_key": task_key}
    raise ValueError("unsupported_verification_target_kind")


def _normalise_options(
    options: Sequence[Mapping[str, Any]],
    *,
    task: Mapping[str, Any],
) -> list[dict[str, Any]]:
    if isinstance(options, (str, bytes)) or not isinstance(options, Sequence):
        raise ValueError("options_must_be_a_sequence")
    if not options:
        raise ValueError("options_required")
    if len(options) > MAX_OPTIONS:
        raise ValueError("option_limit_exceeded")

    criteria_lookup = {item.casefold(): item for item in task["acceptance_criteria"]}
    seen_option_ids: set[str] = set()
    normalised: list[dict[str, Any]] = []

    for raw in options:
        if not isinstance(raw, Mapping):
            raise ValueError("option_must_be_an_object")
        option_id = _text(raw.get("option_id"), "option_id", max_length=128)
        if option_id in seen_option_ids:
            raise ValueError("duplicate_option_id")
        seen_option_ids.add(option_id)
        summary = _text(raw.get("summary"), "option_summary")
        rationale = _text(
            raw.get("rationale"), "option_rationale", required=False, max_length=4096
        )
        if "reversible" in raw and not isinstance(raw.get("reversible"), bool):
            raise ValueError("option_reversible_must_be_boolean")
        reversible = raw.get("reversible") is True
        risk_score = _optional_unit_score(raw.get("risk_score"), "option_risk_score")
        expected_value_cents = _optional_number(
            raw.get("expected_value_cents"), "expected_value_cents"
        )
        expected_cost_cents = _optional_number(
            raw.get("expected_cost_cents"), "expected_cost_cents"
        )
        required_authority_mode = (
            _text(
                raw.get("required_authority_mode"),
                "required_authority_mode",
                required=False,
                max_length=32,
            ).upper()
            or "OBSERVE"
        )
        if required_authority_mode not in AUTHORITY_MODES:
            raise ValueError("unsupported_required_authority_mode")
        side_effect_class = (
            _text(
                raw.get("side_effect_class"),
                "side_effect_class",
                required=False,
                max_length=64,
            ).lower()
            or "none"
        )
        if side_effect_class not in SIDE_EFFECT_CLASSES:
            raise ValueError("unsupported_side_effect_class")

        required_capabilities = _string_list(
            raw.get("required_capabilities", []), "required_capabilities", max_items=MAX_GRANTS
        )
        assumptions = _string_list(raw.get("assumptions", []), "assumptions", max_items=MAX_ITEMS)
        stop_conditions = _string_list(
            raw.get("stop_conditions", []), "stop_conditions", max_items=MAX_ITEMS
        )
        evidence_refs = _string_list(
            raw.get("evidence_refs", []), "evidence_refs", max_items=MAX_EVIDENCE_REFS
        )
        produces = _string_list(
            raw.get("produces", []), "produces", max_items=MAX_ITEMS
        )
        supports_goal_keys = _string_list(
            raw.get("supports_goal_keys", []),
            "supports_goal_keys",
            max_items=MAX_GOALS,
        )

        addresses_criteria: list[str] = []
        for item in _string_list(
            raw.get("addresses_criteria", []), "addresses_criteria", max_items=MAX_ITEMS
        ):
            canonical = criteria_lookup.get(item.casefold())
            if canonical is None:
                raise ValueError("addresses_criteria_not_in_task")
            if canonical not in addresses_criteria:
                addresses_criteria.append(canonical)

        raw_conditions = raw.get("required_world_conditions", [])
        if isinstance(raw_conditions, (str, bytes)) or not isinstance(
            raw_conditions, Sequence
        ):
            raise ValueError("required_world_conditions_must_be_a_sequence")
        if len(raw_conditions) > MAX_CONDITIONS:
            raise ValueError("required_world_conditions_limit_exceeded")
        conditions: list[dict[str, Any]] = []
        for condition in raw_conditions:
            if not isinstance(condition, Mapping):
                raise ValueError("world_condition_must_be_an_object")
            min_support = _optional_number(
                condition.get("min_support_score", 0.0),
                "world_condition_min_support_score",
                minimum=0.0,
                maximum=1.0,
            )
            min_sources = condition.get("min_independent_source_count", 1)
            if (
                isinstance(min_sources, bool)
                or not isinstance(min_sources, int)
                or min_sources < 1
            ):
                raise ValueError("world_condition_min_independent_source_count_invalid")
            require_no_conflict = condition.get("require_no_conflict", True)
            if not isinstance(require_no_conflict, bool):
                raise ValueError("world_condition_require_no_conflict_must_be_boolean")
            conditions.append({
                "subject_ref": _text(
                    condition.get("subject_ref"), "world_condition_subject_ref"
                ),
                "predicate": _text(
                    condition.get("predicate"),
                    "world_condition_predicate",
                    max_length=256,
                ).lower(),
                "value": _text(condition.get("value"), "world_condition_value"),
                "min_support_score": min_support if min_support is not None else 0.0,
                "min_independent_source_count": min_sources,
                "require_no_conflict": require_no_conflict,
            })

        raw_steps = raw.get("steps", [])
        if isinstance(raw_steps, (str, bytes)) or not isinstance(raw_steps, Sequence):
            raise ValueError("option_steps_must_be_a_sequence")
        if not raw_steps:
            raise ValueError("option_steps_required")
        if len(raw_steps) > MAX_STEPS_PER_OPTION:
            raise ValueError("option_steps_limit_exceeded")
        steps: list[dict[str, Any]] = []
        seen_steps: set[str] = set()
        for raw_step in raw_steps:
            if not isinstance(raw_step, Mapping):
                raise ValueError("step_must_be_an_object")
            step_id = _text(raw_step.get("step_id"), "step_id", max_length=128)
            if step_id in seen_steps:
                raise ValueError("duplicate_step_id")
            seen_steps.add(step_id)
            description = _text(raw_step.get("description"), "step_description")
            depends_on = _string_list(
                raw_step.get("depends_on", []), "step_depends_on", max_items=MAX_STEPS_PER_OPTION
            )
            specialist = _text(
                raw_step.get("specialist_discipline"),
                "step_specialist_discipline",
                required=False,
                max_length=256,
            )
            step_side_effect = (
                _text(
                    raw_step.get("side_effect_class"),
                    "step_side_effect_class",
                    required=False,
                    max_length=64,
                ).lower()
                or "none"
            )
            if step_side_effect not in SIDE_EFFECT_CLASSES:
                raise ValueError("unsupported_step_side_effect_class")
            steps.append({
                "step_id": step_id,
                "description": description,
                "depends_on": depends_on,
                "specialist_discipline": specialist or None,
                "required_capabilities": _string_list(
                    raw_step.get("required_capabilities", []),
                    "step_required_capabilities",
                    max_items=MAX_GRANTS,
                ),
                "side_effect_class": step_side_effect,
                "evidence_refs": _string_list(
                    raw_step.get("evidence_refs", []),
                    "step_evidence_refs",
                    max_items=MAX_EVIDENCE_REFS,
                ),
                "produces": _string_list(
                    raw_step.get("produces", []), "step_produces", max_items=MAX_ITEMS
                ),
                "verification_target": _normalise_verification_target(
                    raw_step.get("verification_target")
                ),
            })

        step_ids = {step["step_id"] for step in steps}
        for step in steps:
            unknown_dependencies = [
                dependency
                for dependency in step["depends_on"]
                if dependency not in step_ids
            ]
            if unknown_dependencies:
                raise ValueError("unknown_step_dependency")
        dependency_order = _topological_step_order(steps)

        normalised.append({
            "option_id": option_id,
            "summary": summary,
            "rationale": rationale or None,
            "reversible": reversible,
            "risk_score": risk_score,
            "expected_value_cents": expected_value_cents,
            "expected_cost_cents": expected_cost_cents,
            "required_authority_mode": required_authority_mode,
            "side_effect_class": side_effect_class,
            "required_capabilities": required_capabilities,
            "assumptions": assumptions,
            "stop_conditions": stop_conditions,
            "evidence_refs": evidence_refs,
            "addresses_criteria": addresses_criteria,
            "produces": produces,
            "supports_goal_keys": supports_goal_keys,
            "required_world_conditions": conditions,
            "steps": steps,
            "dependency_order": dependency_order,
        })
    return normalised


def _topological_step_order(steps: Sequence[Mapping[str, Any]]) -> list[str]:
    dependencies = {
        step["step_id"]: set(step["depends_on"]) for step in steps
    }
    order: list[str] = []
    resolved: set[str] = set()
    remaining = set(dependencies)
    while remaining:
        ready = sorted(
            step_id
            for step_id in remaining
            if dependencies[step_id] <= resolved
        )
        if not ready:
            raise ValueError("step_dependency_cycle")
        order.extend(ready)
        resolved.update(ready)
        remaining.difference_update(ready)
    return order


def _side_effect_blockers(
    side_effect_class: str,
    *,
    authority_mode: str,
    approval_present: bool,
) -> list[str]:
    if side_effect_class == "none":
        return []
    if side_effect_class == "reversible_internal":
        if AUTHORITY_ORDER[authority_mode] < AUTHORITY_ORDER["ASSIST"]:
            return [f"side_effect_requires_assist:{side_effect_class}"]
        return []
    blockers = []
    if authority_mode != "GUARDED_EXECUTE":
        blockers.append(f"side_effect_requires_guarded_execute:{side_effect_class}")
    elif approval_present is not True:
        blockers.append(f"approval_required_for_side_effect:{side_effect_class}")
    return blockers


def _runtime_requirements_block(
    option: Mapping[str, Any],
) -> bool:
    if option["required_authority_mode"] == "GUARDED_EXECUTE":
        return True
    if option["side_effect_class"] not in {"none", "reversible_internal"}:
        return True
    for step in option["steps"]:
        if step["side_effect_class"] not in {"none", "reversible_internal"}:
            return True
    return False


def _check_world_conditions(
    conditions: Sequence[Mapping[str, Any]],
    world: Mapping[str, Any] | None,
) -> tuple[list[dict[str, Any]], list[str]]:
    checks: list[dict[str, Any]] = []
    blockers: list[str] = []
    for condition in conditions:
        subject = condition["subject_ref"]
        predicate = condition["predicate"]
        value = condition["value"]
        row = {
            "subject_ref": subject,
            "predicate": predicate,
            "value": value,
            "min_support_score": condition["min_support_score"],
            "min_independent_source_count": condition["min_independent_source_count"],
            "require_no_conflict": condition["require_no_conflict"],
            "status": "NOT_EVALUATED",
            "matched_support_score": None,
            "matched_independent_source_count": None,
            "matched_epistemic_status": None,
            "matched_evidence_refs": [],
            "claim_is_verified_truth": False,
        }
        if world is None:
            row["status"] = "NOT_EVALUATED_NO_WORLD_STATE"
            blockers.append("world_state_required_for_option_conditions")
            checks.append(row)
            continue

        disputed = condition["require_no_conflict"] and any(
            conflict["subject_ref"] == subject and conflict["predicate"] == predicate
            for conflict in world["conflicts"]
        )
        matches = [
            belief
            for belief in world["beliefs"]
            if belief["subject_ref"] == subject
            and belief["predicate"] == predicate
            and belief["value"] == value
        ]
        if disputed:
            row["status"] = "DISPUTED"
            blockers.append(f"world_condition_disputed:{subject}:{predicate}")
        elif not matches:
            row["status"] = "NOT_SUPPORTED"
            blockers.append(
                f"world_condition_not_supported:{subject}:{predicate}:{value}"
            )
        else:
            best = sorted(
                matches,
                key=lambda item: (
                    -item["support_score"],
                    -item["independent_source_count"],
                    item["subject_ref"],
                ),
            )[0]
            row["matched_support_score"] = best["support_score"]
            row["matched_independent_source_count"] = best["independent_source_count"]
            row["matched_epistemic_status"] = best["epistemic_status"]
            row["matched_evidence_refs"] = list(best["evidence_refs"])
            if (
                best["support_score"] < condition["min_support_score"]
                or best["independent_source_count"]
                < condition["min_independent_source_count"]
            ):
                row["status"] = "INSUFFICIENT_SUPPORT"
                blockers.append(
                    f"world_condition_insufficient_support:{subject}:{predicate}"
                )
            else:
                row["status"] = "SUPPORTED_HYPOTHESIS"
        checks.append(row)
    return checks, blockers


def _capability_reviews(
    capability_keys: Sequence[str],
    *,
    agent_id: str,
    authority_mode: str,
    granted_capabilities: Sequence[str],
    approval_present: bool,
) -> tuple[list[dict[str, Any]], list[str]]:
    reviews: list[dict[str, Any]] = []
    blockers: list[str] = []
    for capability in capability_keys:
        review = review_capability_request({
            "agent_id": agent_id,
            "capability": capability,
            "authority_mode": authority_mode,
            "granted_capabilities": list(granted_capabilities),
            "approval_present": approval_present,
        })
        reviews.append(review)
        for blocker in review.get("blockers", []):
            blockers.append(f"capability_not_permitted:{capability}:{blocker}")
    return reviews, blockers


def _next_evidence_steps(blockers: Sequence[str], unknowns: Sequence[str]) -> list[str]:
    actions: list[str] = []
    for code in list(blockers) + [f"unknown:{item}" for item in unknowns]:
        if code.startswith(("specialist_not_resolved:", "requested_specialist_not_resolved:", "unknown:specialist_availability_not_resolved:")):
            action = "resolve_and_evidence_specialist_availability"
        elif code.startswith("requested_specialist_not_assigned:"):
            action = "assign_requested_specialist_to_plan_step"
        elif code.startswith(("world_condition_not_supported:", "world_condition_insufficient_support:")):
            action = "obtain_independent_world_evidence"
        elif code.startswith("world_condition_disputed:"):
            action = "resolve_world_conflict_with_discriminating_evidence"
        elif code == "world_state_required_for_option_conditions":
            action = "supply_world_state_projection"
        elif code.startswith("capability_not_permitted:"):
            action = "review_capability_authority_with_governor_owner"
        elif code.startswith("evidence_ref_not_in_grounding_scope:"):
            action = "attach_missing_evidence_to_task_or_remove_claim"
        elif code.startswith("acceptance_criteria_not_addressed:"):
            action = "map_acceptance_criteria_to_plan_steps"
        elif code.startswith("requested_artifact_not_addressed:"):
            action = "map_requested_artifacts_to_plan_steps"
        elif code.startswith("astra_primary_goal_not_supported:"):
            action = "align_option_with_primary_astra_goal"
        elif code.startswith("astra_goal_key_not_declared:"):
            action = "use_declared_astra_goal_keys"
        elif code.startswith(
            ("astra_goal_context_not_available:", "unknown:astra_goal_context_")
        ):
            action = "refresh_astra_executive_snapshot_or_retain_held_state"
        elif code in {"assumptions_required", "stop_conditions_required"}:
            action = "add_explicit_assumptions_and_stop_conditions"
        elif code.startswith("approval_required_for_side_effect:"):
            action = "obtain_required_owner_or_founder_approval_before_execution"
        elif code.startswith(("authority_mode_insufficient:", "side_effect_requires_")):
            action = "hold_for_sufficient_authority_mode"
        elif code == "unknown:no_eligible_plan_option":
            action = "repair_or_add_grounded_candidate_option"
        else:
            continue
        if action not in actions:
            actions.append(action)
    return actions


def _digest(payload: Mapping[str, Any]) -> str:
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("utf-8")
    return sha256(encoded).hexdigest()


def normalise_plan_option(
    task_packet: Mapping[str, Any], option: Mapping[str, Any]
) -> dict[str, Any]:
    """Validate one candidate option against the planner contract.

    Raises ``ValueError`` for structural errors. Semantic blockers such as
    ungrounded evidence or missing criteria mappings are evaluated by
    ``build_deliberative_plan``.
    """
    task = _validate_task_packet(task_packet)
    return _normalise_options([option], task=task)[0]


def build_deliberative_plan(
    task_packet: Mapping[str, Any],
    options: Sequence[Mapping[str, Any]],
    *,
    world_state: Mapping[str, Any] | None = None,
    available_specialists: Sequence[Mapping[str, Any]] = (),
    granted_capabilities: Sequence[str] = (),
    authority_mode: str = "OBSERVE",
    approval_present: bool = False,
    agent_id: str = "athena",
    evaluated_at: str | None = None,
    specialist_source: str = "caller_supplied",
    memory_source: str = "query_only",
    memory_tenant_id: str | None = None,
    memory_retrieved_at: str | None = None,
    astra_goal_source: str = "none",
) -> dict[str, Any]:
    """Evaluate candidate plan options and return an auditable plan preview.

    Structural contract errors raise ``ValueError``. Epistemic, grounding,
    specialist, world-condition, capability and authority gaps are recorded as
    option blockers and put the plan in ``HELD`` state. No option is executed.
    """
    task = _validate_task_packet(task_packet)
    world = _validate_world_state(world_state) if world_state is not None else None
    specialist_source = (
        _text(
            specialist_source, "specialist_source", required=False, max_length=32
        ).lower()
        or "caller_supplied"
    )
    if specialist_source not in SPECIALIST_SOURCES:
        raise ValueError("unsupported_specialist_source")
    if specialist_source == "caller_supplied":
        resolved_specialists, declared_unavailable = _normalise_specialists(
            available_specialists
        )
        unresolved_reasons: dict[str, str] = {}
        owner_resolution = None
    else:
        if available_specialists:
            raise ValueError("ambiguous_specialist_sources")
        resolved_specialists = {}
        declared_unavailable = set()
        unresolved_reasons = {}
        owner_resolution = None

    memory_source = (
        _text(memory_source, "memory_source", required=False, max_length=32).lower()
        or "query_only"
    )
    if memory_source not in MEMORY_SOURCES:
        raise ValueError("unsupported_memory_source")
    if memory_tenant_id is not None:
        memory_tenant_id = _text(
            memory_tenant_id, "memory_tenant_id", max_length=256
        )
        if memory_source != "owners":
            raise ValueError("memory_tenant_id_requires_owners_source")
    if memory_retrieved_at is not None:
        memory_retrieved_at = _aware_timestamp(
            memory_retrieved_at, "memory_retrieved_at"
        )
    astra_goal_source = (
        _text(
            astra_goal_source,
            "astra_goal_source",
            required=False,
            max_length=32,
        ).lower()
        or "none"
    )
    if astra_goal_source not in ASTRA_GOAL_CONTEXT_SOURCES:
        raise ValueError("unsupported_astra_goal_source")
    astra_context = (
        load_astra_goal_context() if astra_goal_source == "owners" else None
    )
    astra_available = bool(
        isinstance(astra_context, Mapping)
        and astra_context.get("status") == "AVAILABLE"
    )
    astra_goal_keys: set[str] = set()
    astra_primary_goal_key: str | None = None
    astra_grounding_refs: list[str] = []
    astra_context_blockers: list[str] = []
    if isinstance(astra_context, Mapping) and not astra_available:
        context_status = str(astra_context.get("status") or "UNKNOWN").lower()
        failure_reason = str(astra_context.get("failure_reason") or "unknown")
        astra_context_blockers.append(
            f"astra_goal_context_not_available:{context_status}:{failure_reason}"
        )
    if astra_available:
        astra_grounding_refs = context_grounding_refs(astra_context)
        astra_goal_keys = {
            str(goal.get("key"))
            for goal in astra_context.get("goals") or []
            if isinstance(goal, Mapping) and goal.get("key")
        }
        primary_goal = astra_context.get("primary_goal")
        if isinstance(primary_goal, Mapping) and primary_goal.get("key"):
            astra_primary_goal_key = str(primary_goal["key"])

    authority_mode = _text(
        authority_mode, "authority_mode", required=False, max_length=32
    ).upper() or "OBSERVE"
    if authority_mode not in AUTHORITY_MODES:
        raise ValueError("unsupported_authority_mode")
    if not isinstance(approval_present, bool):
        raise ValueError("approval_present_must_be_boolean")
    agent_id = _text(agent_id, "agent_id", max_length=256)
    grants = _string_list(
        granted_capabilities, "granted_capabilities", max_items=MAX_GRANTS
    )
    generated_at = (
        _aware_timestamp(evaluated_at, "evaluated_at")
        if evaluated_at is not None
        else datetime.now(timezone.utc).isoformat()
    )

    grounding_refs = set(task["grounding_evidence_refs"])
    if world is not None:
        grounding_refs |= world["evidence_refs"]
    grounding_refs.update(astra_grounding_refs)

    normalised_options = _normalise_options(options, task=task)

    if specialist_source == "owners":
        disciplines: list[str] = []
        seen_disciplines: set[str] = set()
        for discipline in task["requested_specialist_disciplines"]:
            key = discipline.casefold()
            if key not in seen_disciplines:
                seen_disciplines.add(key)
                disciplines.append(discipline)
        for option in normalised_options:
            for step in option["steps"]:
                discipline = step["specialist_discipline"]
                if not discipline:
                    continue
                key = discipline.casefold()
                if key not in seen_disciplines:
                    seen_disciplines.add(key)
                    disciplines.append(discipline)
        if disciplines:
            owner_resolution = resolve_specialist_disciplines(disciplines)
            (
                resolved_specialists,
                declared_unavailable,
                unresolved_reasons,
            ) = _owner_specialist_maps(owner_resolution)

    requested_specialists = task["requested_specialist_disciplines"]
    requested_resolution: dict[str, dict[str, Any]] = {}
    for discipline in requested_specialists:
        key = discipline.casefold()
        if key in resolved_specialists:
            requested_resolution[discipline] = dict(resolved_specialists[key])
        else:
            requested_resolution[discipline] = {
                "discipline": discipline,
                "status": "NOT_RESOLVED",
                "reason": unresolved_reasons.get(
                    key,
                    (
                        "declared_unavailable"
                        if key in declared_unavailable
                        else "not_registered_with_planner"
                    ),
                ),
                "owner": None,
                "evidence_ref": None,
                "authenticated": False,
                "owner_record_verified": False,
                "agent_identity_authenticated": False,
                "execution_authority": "none",
            }

    option_results: list[dict[str, Any]] = []
    for option in normalised_options:
        blockers: list[str] = []
        if astra_goal_source == "owners":
            blockers.extend(astra_context_blockers)
        if not option["assumptions"]:
            blockers.append("assumptions_required")
        if not option["stop_conditions"]:
            blockers.append("stop_conditions_required")

        if (
            AUTHORITY_ORDER[option["required_authority_mode"]]
            > AUTHORITY_ORDER[authority_mode]
        ):
            blockers.append(
                f"authority_mode_insufficient:{option['required_authority_mode']}"
            )

        side_effects = {option["side_effect_class"]}
        for step in option["steps"]:
            side_effects.add(step["side_effect_class"])
        for side_effect in sorted(side_effects):
            blockers.extend(
                _side_effect_blockers(
                    side_effect,
                    authority_mode=authority_mode,
                    approval_present=approval_present,
                )
            )

        declared_evidence = set(option["evidence_refs"])
        for step in option["steps"]:
            declared_evidence.update(step["evidence_refs"])
        ungrounded = sorted(declared_evidence - grounding_refs)
        for ref in ungrounded:
            blockers.append(f"evidence_ref_not_in_grounding_scope:{ref}")

        addressed = {
            item.casefold() for item in option["addresses_criteria"]
        }
        for criterion in task["acceptance_criteria"]:
            if criterion.casefold() not in addressed:
                blockers.append(f"acceptance_criteria_not_addressed:{criterion}")

        produces_lookup = {item.casefold() for item in option["produces"]}
        for step in option["steps"]:
            produces_lookup.update(item.casefold() for item in step["produces"])
        for artifact in task["requested_artifacts"]:
            if artifact.casefold() not in produces_lookup:
                blockers.append(f"requested_artifact_not_addressed:{artifact}")

        used_disciplines: list[str] = []
        step_specialist_resolution: dict[str, dict[str, Any]] = {}
        for step in option["steps"]:
            discipline = step["specialist_discipline"]
            if not discipline:
                continue
            if discipline not in used_disciplines:
                used_disciplines.append(discipline)
            key = discipline.casefold()
            if key in resolved_specialists:
                step_specialist_resolution[discipline] = dict(resolved_specialists[key])
            else:
                step_specialist_resolution[discipline] = {
                    "discipline": discipline,
                    "status": "NOT_RESOLVED",
                    "reason": unresolved_reasons.get(
                        key,
                        (
                            "declared_unavailable"
                            if key in declared_unavailable
                            else "not_registered_with_planner"
                        ),
                    ),
                    "owner": None,
                    "evidence_ref": None,
                    "authenticated": False,
                    "owner_record_verified": False,
                    "agent_identity_authenticated": False,
                    "execution_authority": "none",
                }
                blockers.append(f"specialist_not_resolved:{discipline}")

        for discipline in requested_specialists:
            key = discipline.casefold()
            if not str(requested_resolution[discipline]["status"]).startswith(
                "RESOLVED"
            ):
                blockers.append(f"requested_specialist_not_resolved:{discipline}")
            if key not in {item.casefold() for item in used_disciplines}:
                blockers.append(f"requested_specialist_not_assigned:{discipline}")

        capability_keys = set(option["required_capabilities"])
        for step in option["steps"]:
            capability_keys.update(step["required_capabilities"])
        capability_reviews, capability_blockers = _capability_reviews(
            sorted(capability_keys),
            agent_id=agent_id,
            authority_mode=authority_mode,
            granted_capabilities=grants,
            approval_present=approval_present,
        )
        blockers.extend(capability_blockers)

        world_condition_checks, world_blockers = _check_world_conditions(
            option["required_world_conditions"], world
        )
        blockers.extend(world_blockers)

        declared_goal_keys = list(option["supports_goal_keys"])
        goal_alignment: dict[str, Any] = {
            "status": "NOT_EVALUATED",
            "primary_goal_key": astra_primary_goal_key,
            "primary_goal_supported": False,
            "supported_goal_keys": list(declared_goal_keys),
            "unknown_goal_keys": [],
            "execution_authority": "none",
        }
        if astra_goal_source == "owners":
            if not astra_available:
                goal_alignment["status"] = "UNKNOWN_CONTEXT_NOT_AVAILABLE"
            else:
                unknown_goal_keys = sorted(
                    key for key in declared_goal_keys if key not in astra_goal_keys
                )
                for key in unknown_goal_keys:
                    blockers.append(f"astra_goal_key_not_declared:{key}")
                primary_supported = (
                    astra_primary_goal_key is not None
                    and astra_primary_goal_key in declared_goal_keys
                )
                if not primary_supported:
                    blockers.append(
                        "astra_primary_goal_not_supported:"
                        f"{astra_primary_goal_key}"
                    )
                if unknown_goal_keys:
                    goal_alignment["status"] = "UNKNOWN_GOAL_KEYS"
                elif primary_supported:
                    goal_alignment["status"] = "PRIMARY_GOAL_SUPPORTED"
                else:
                    goal_alignment["status"] = "PRIMARY_GOAL_NOT_SUPPORTED"
                goal_alignment["primary_goal_supported"] = primary_supported
                goal_alignment["unknown_goal_keys"] = unknown_goal_keys

        unique_blockers = sorted(set(blockers))
        steps_by_id = {step["step_id"]: step for step in option["steps"]}
        ordered_steps = []
        for step_id in option["dependency_order"]:
            step = dict(steps_by_id[step_id])
            discipline = step["specialist_discipline"]
            step["specialist_resolution"] = (
                step_specialist_resolution.get(discipline) if discipline else None
            )
            ordered_steps.append(step)

        expected_gross = (
            option["expected_value_cents"] - option["expected_cost_cents"]
            if option["expected_value_cents"] is not None
            and option["expected_cost_cents"] is not None
            else None
        )
        requires_human_approval = _runtime_requirements_block(option) or any(
            isinstance(review.get("capability_definition"), Mapping)
            and review["capability_definition"].get("approval_required") is True
            for review in capability_reviews
        )
        option_results.append({
            "option_id": option["option_id"],
            "summary": option["summary"],
            "rationale": option["rationale"],
            "reversible": option["reversible"],
            "risk_score": option["risk_score"],
            "expected_value_cents": option["expected_value_cents"],
            "expected_cost_cents": option["expected_cost_cents"],
            "expected_gross_value_cents": expected_gross,
            "required_authority_mode": option["required_authority_mode"],
            "side_effect_class": option["side_effect_class"],
            "side_effect_classes_declared": sorted(side_effects),
            "required_capabilities": sorted(capability_keys),
            "capability_reviews": capability_reviews,
            "assumptions": list(option["assumptions"]),
            "stop_conditions": list(option["stop_conditions"]),
            "evidence_refs": list(option["evidence_refs"]),
            "addresses_criteria": list(option["addresses_criteria"]),
            "produces": list(option["produces"]),
            "supports_goal_keys": list(option["supports_goal_keys"]),
            "astra_goal_alignment": goal_alignment,
            "required_world_conditions": list(option["required_world_conditions"]),
            "world_condition_checks": world_condition_checks,
            "specialist_resolution": step_specialist_resolution,
            "dependency_order": list(option["dependency_order"]),
            "steps": ordered_steps,
            "requires_human_approval": requires_human_approval,
            "status": "ELIGIBLE" if not unique_blockers else "HELD",
            "blockers": unique_blockers,
        })

    option_results.sort(key=lambda item: item["option_id"])
    eligible = [item for item in option_results if item["status"] == "ELIGIBLE"]

    def ranking_key(item: Mapping[str, Any]) -> tuple[Any, ...]:
        risk = item["risk_score"]
        gross = item["expected_gross_value_cents"]
        cost = item["expected_cost_cents"]
        return (
            0 if item["reversible"] else 1,
            0 if risk is not None else 1,
            risk if risk is not None else 0.0,
            0 if gross is not None else 1,
            -gross if gross is not None else 0.0,
            0 if cost is not None else 1,
            cost if cost is not None else 0.0,
            item["option_id"],
        )

    ranked_eligible = sorted(eligible, key=ranking_key)
    selected = ranked_eligible[0] if ranked_eligible else None
    plan_state = (
        "READY_FOR_INDEPENDENT_REVIEW" if selected is not None else "HELD"
    )

    if selected is not None:
        top_blockers: list[str] = []
        selected_addressed = list(selected["addresses_criteria"])
        selected_unaddressed = [
            criterion
            for criterion in task["acceptance_criteria"]
            if criterion.casefold()
            not in {item.casefold() for item in selected_addressed}
        ]
    else:
        top_blockers = sorted({
            blocker for item in option_results for blocker in item["blockers"]
        })
        selected_addressed = []
        selected_unaddressed = list(task["acceptance_criteria"])

    unknowns: list[str] = []
    if world is None:
        unknowns.append("world_state_not_supplied")
    else:
        if world["state"] == "UNKNOWN":
            unknowns.append("world_state_unknown")
        if world["conflicts"]:
            unknowns.append("world_state_has_unresolved_conflicts")
    for discipline in requested_specialists:
        if not str(requested_resolution[discipline]["status"]).startswith(
            "RESOLVED"
        ):
            unknowns.append(f"specialist_availability_not_resolved:{discipline}")
    if astra_goal_source == "owners" and not astra_available:
        context_status = str(
            (astra_context or {}).get("status") or "UNKNOWN"
        ).lower()
        unknowns.append(f"astra_goal_context_{context_status}")
    if selected is None:
        unknowns.append("no_eligible_plan_option")

    entity_refs: list[str] = []
    if world is not None:
        entity_refs = sorted({
            belief["subject_ref"] for belief in world["beliefs"]
        })[:MAX_ITEMS]
    topic_keys = list(task["domain_hints"]) + [task["task_mode"]]
    memory_query = build_memory_query(
        task_type="planning",
        task_id=task["task_id"],
        entity_refs=entity_refs,
        topic_keys=topic_keys,
        max_items_per_type=20,
    )
    if memory_source == "owners" and "outcome_conditioned" not in memory_query[
        "memory_types"
    ]:
        # Verified prior experience is stored as outcome-conditioned memory by
        # the experience adapter. Planning may retrieve it read-only through
        # the existing memory owner; unverified outcomes stay disabled by the
        # query contract's filters.
        memory_query["memory_types"].append("outcome_conditioned")
    if memory_source == "owners":
        retrieval_kwargs: dict[str, Any] = {}
        if memory_tenant_id is not None:
            retrieval_kwargs["tenant_id"] = memory_tenant_id
        if memory_retrieved_at is not None:
            retrieval_kwargs["retrieved_at"] = memory_retrieved_at
        memory_retrieval = retrieve_memory(memory_query, **retrieval_kwargs)
    else:
        memory_retrieval = None

    plan_payload = {
        "task_id": task["task_id"],
        "selected_option_id": selected["option_id"] if selected is not None else None,
        "steps": [
            {
                "step_id": step["step_id"],
                "description": step["description"],
                "depends_on": step["depends_on"],
                "specialist_discipline": step["specialist_discipline"],
                "required_capabilities": step["required_capabilities"],
                "side_effect_class": step["side_effect_class"],
                "evidence_refs": step["evidence_refs"],
                "produces": step["produces"],
                "verification_target": step.get("verification_target"),
            }
            for step in (selected["steps"] if selected is not None else [])
        ],
    }
    if astra_available:
        plan_payload["astra_goal_context_digest"] = astra_context[
            "snapshot_digest"
        ]
        plan_payload["astra_primary_goal_key"] = astra_primary_goal_key
    plan_digest = _digest(plan_payload)

    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": generated_at,
        "task_id": task["task_id"],
        "objective": task["objective"],
        "task_mode": task["task_mode"],
        "problem_source": task["problem_source"],
        "plan_state": plan_state,
        "selected_option_id": selected["option_id"] if selected is not None else None,
        "selected_plan": selected,
        "options": option_results,
        "eligible_option_ids": [item["option_id"] for item in ranked_eligible],
        "held_option_ids": sorted(
            item["option_id"] for item in option_results if item["status"] == "HELD"
        ),
        "ranking": [
            {
                "rank": index + 1,
                "option_id": item["option_id"],
                "reversible": item["reversible"],
                "risk_score": item["risk_score"],
                "expected_gross_value_cents": item["expected_gross_value_cents"],
                "expected_cost_cents": item["expected_cost_cents"],
            }
            for index, item in enumerate(ranked_eligible)
        ],
        "selection_policy": SELECTION_POLICY,
        "missing_value_policy": MISSING_VALUE_POLICY,
        "plan_digest": plan_digest,
        "plan_ref": f"athena-plan:{plan_digest[:32]}",
        "task_acceptance_criteria": list(task["acceptance_criteria"]),
        "selected_addressed_criteria": selected_addressed,
        "selected_unaddressed_criteria": selected_unaddressed,
        "requested_artifacts": list(task["requested_artifacts"]),
        "requested_specialist_disciplines": list(requested_specialists),
        "requested_specialist_resolution": requested_resolution,
        "requested_resolved_specialists": sorted(resolved_specialists),
        "declared_unavailable_specialists": sorted(declared_unavailable),
        "specialist_resolution_source": specialist_source,
        "specialist_resolution_owner_records_verified": sum(
            1
            for row in resolved_specialists.values()
            if row.get("owner_record_verified") is True
        ),
        "specialist_resolution_trace": (
            None
            if owner_resolution is None
            else {
                "schema_version": owner_resolution["schema_version"],
                "specialist_count": owner_resolution["specialist_count"],
                "resolved_count": owner_resolution["resolved_count"],
                "unresolved_count": owner_resolution["unresolved_count"],
                "agent_identity_authenticated_count": 0,
                "specialist_availability_authenticated": False,
                "owners_composed": list(
                    owner_resolution["owners_composed"]
                ),
                "execution_authority": "none",
            }
        ),
        "grounding_evidence_refs": sorted(grounding_refs),
        "task_evidence_state": {
            "evidence_refs": list(task["evidence_refs"]),
            "data_refs": list(task["data_refs"]),
            "sensory_evidence_refs": list(task["sensory_evidence_refs"]),
            "constraints": list(task["constraints"]),
        },
        "world_state_trace": (
            None
            if world is None
            else {
                "world_state_ref": world["world_state_ref"],
                "generated_at": world["generated_at"],
                "source_evaluated_at": world["source_evaluated_at"],
                "state": world["state"],
                "coverage": world["coverage"],
                "hypotheses_are_not_verified_truth": True,
                "execution_authority": "none",
            }
        ),
        "memory_query": memory_query,
        "memory_source": memory_source,
        "memory_tenant_id": memory_tenant_id,
        "memory_retrieval": memory_retrieval,
        "astra_goal_source": astra_goal_source,
        "astra_goal_context": (
            dict(astra_context) if isinstance(astra_context, Mapping) else None
        ),
        "astra_goal_context_trace": (
            None
            if astra_goal_source == "none"
            else {
                "status": (
                    astra_context.get("status")
                    if isinstance(astra_context, Mapping)
                    else "UNKNOWN"
                ),
                "failure_reason": (
                    astra_context.get("failure_reason")
                    if isinstance(astra_context, Mapping)
                    else None
                ),
                "source_owner": (
                    astra_context.get("source_owner")
                    if isinstance(astra_context, Mapping)
                    else None
                ),
                "source_ref": (
                    astra_context.get("source_ref")
                    if isinstance(astra_context, Mapping)
                    else None
                ),
                "snapshot_digest": (
                    astra_context.get("snapshot_digest")
                    if isinstance(astra_context, Mapping)
                    else None
                ),
                "primary_goal_key": astra_primary_goal_key,
                "goal_count": (
                    astra_context.get("goal_count")
                    if isinstance(astra_context, Mapping)
                    else 0
                ),
                "world_state_observed_at": (
                    astra_context.get("world_state_observed_at")
                    if isinstance(astra_context, Mapping)
                    else None
                ),
                "grounding_refs_added": list(astra_grounding_refs),
                "owner_schema_validated": astra_available,
                "authority_transferred": False,
                "execution_authority": "none",
            }
        ),
        "selected_astra_goal_alignment": (
            None
            if selected is None
            else dict(selected["astra_goal_alignment"])
        ),
        "verification_requirements": {
            "independent_verifier": True,
            "evidence_check": True,
            "freshness_check": True,
            "policy_check": True,
            "world_hypotheses_are_not_verified_truth": True,
            "execution_requires_separate_authority": True,
            "human_approval_required": bool(
                selected is not None and selected["requires_human_approval"]
            ),
            "independent_verification": "REQUIRED_NOT_PERFORMED",
        },
        "blockers": top_blockers,
        "unknowns": sorted(dict.fromkeys(unknowns)),
        "next_evidence_steps": _next_evidence_steps(top_blockers, unknowns),
        "capability_inputs": {
            "agent_id": agent_id,
            "authority_mode": authority_mode,
            "approval_present": approval_present,
            "granted_capabilities": list(grants),
            "caller_supplied_not_authenticated": True,
            "policy_owner": "WARDEN/Governor/Control Fabric remain the authority owners",
        },
        "specialist_availability_authenticated": False,
        "evidence_authenticity_verified": False,
        "private_chain_of_thought_persisted": False,
        "execution_ready": False,
        "execution_authority": "none",
        "execution_performed": False,
        "tasks_scheduled": False,
        "persistence_performed": False,
        "external_actions_performed": False,
        "model_inference_performed": False,
        "model_weight_mutation": False,
        "policy_mutation": False,
        "permission_expansion": False,
    }


def run_cognitive_cycle_preview(
    task_packet: Mapping[str, Any],
    options: Sequence[Mapping[str, Any]],
    *,
    observations: Sequence[Mapping[str, Any]] = (),
    fusion_result: Mapping[str, Any] | None = None,
    world_state: Mapping[str, Any] | None = None,
    available_specialists: Sequence[Mapping[str, Any]] = (),
    granted_capabilities: Sequence[str] = (),
    authority_mode: str = "OBSERVE",
    approval_present: bool = False,
    agent_id: str = "athena",
    evaluated_at: str | None = None,
    source_reliability: Mapping[str, float] | None = None,
    specialist_source: str = "caller_supplied",
    memory_source: str = "query_only",
    memory_tenant_id: str | None = None,
    astra_goal_source: str = "none",
) -> dict[str, Any]:
    """Run the bounded headless ATHENA preview cycle without side effects.

    Stages: task intake validation -> optional evidence fusion -> optional
    world-state projection -> deliberative planning -> metacognitive review
    -> independent-verification assessment -> memory query contract.
    Independent verification evidence and governed execution are not
    performed by this preview.
    """
    if isinstance(observations, (str, bytes)) or not isinstance(observations, Sequence):
        raise ValueError("observations_must_be_a_sequence")
    if len(observations) > MAX_OBSERVATIONS:
        raise ValueError("observation_limit_exceeded")
    if observations and fusion_result is not None:
        raise ValueError("ambiguous_fusion_inputs")
    if world_state is not None and (observations or fusion_result is not None):
        raise ValueError("ambiguous_world_state_inputs")
    if source_reliability is not None and not isinstance(source_reliability, Mapping):
        raise ValueError("source_reliability_must_be_a_mapping")
    if evaluated_at is not None:
        _aware_timestamp(evaluated_at, "evaluated_at")

    fusion = None
    built_world_state = world_state
    if observations:
        fusion = fuse_multimodal_perception_evidence(
            observations,
            evaluated_at=evaluated_at,
            source_reliability=source_reliability,
        )
    elif fusion_result is not None:
        fusion = fusion_result

    fusion_trace = _validate_fusion_result(fusion) if fusion is not None else None
    if fusion is not None:
        built_world_state = build_cognitive_world_state(
            fusion, generated_at=evaluated_at
        )
    elif world_state is not None:
        _validate_world_state(world_state)

    plan = build_deliberative_plan(
        task_packet,
        options,
        world_state=built_world_state,
        available_specialists=available_specialists,
        granted_capabilities=granted_capabilities,
        authority_mode=authority_mode,
        approval_present=approval_present,
        agent_id=agent_id,
        evaluated_at=evaluated_at,
        specialist_source=specialist_source,
        memory_source=memory_source,
        memory_tenant_id=memory_tenant_id,
        astra_goal_source=astra_goal_source,
    )
    from empire_os.cognitive_decision import evaluate_plan_decision

    decision = evaluate_plan_decision(plan, evaluated_at=evaluated_at)
    review_state = decision["metacognitive_review"]["review_state"]
    verification_status = decision["independent_verification"]["status"]

    return {
        "schema_version": CYCLE_SCHEMA_VERSION,
        "generated_at": plan["generated_at"],
        "task_id": plan["task_id"],
        "objective": plan["objective"],
        "pipeline_stages": [
            {"stage": "task_intake_validation", "status": "VALIDATED"},
            {
                "stage": "perception_fusion",
                "status": "PERFORMED" if fusion_trace is not None else "NOT_SUPPLIED",
            },
            {
                "stage": "world_state_projection",
                "status": "AVAILABLE"
                if built_world_state is not None
                else "NOT_SUPPLIED",
            },
            {"stage": "deliberative_planning", "status": plan["plan_state"]},
            {"stage": "metacognitive_review", "status": review_state},
            {
                "stage": "independent_verification",
                "status": verification_status,
            },
            {
                "stage": "memory_query_contract",
                "status": (
                    "PERFORMED_READ_ONLY"
                    if plan["memory_source"] == "owners"
                    else "PROPOSED_READ_ONLY"
                ),
            },
            {"stage": "governed_execution", "status": "NOT_PERFORMED"},
        ],
        "fusion_trace": fusion_trace,
        "world_state_trace": plan["world_state_trace"],
        "plan": plan,
        "decision": decision,
        "memory_query": plan["memory_query"],
        "memory_source": plan["memory_source"],
        "memory_retrieval": plan["memory_retrieval"],
        "astra_goal_source": plan["astra_goal_source"],
        "astra_goal_context": plan["astra_goal_context"],
        "astra_goal_context_trace": plan["astra_goal_context_trace"],
        "specialist_resolution_source": plan[
            "specialist_resolution_source"
        ],
        "headless": True,
        "execution_ready": False,
        "execution_authority": "none",
        "execution_performed": False,
        "tasks_scheduled": False,
        "persistence_performed": False,
        "external_actions_performed": False,
        "model_inference_performed": False,
        "raw_media_persisted": False,
        "private_chain_of_thought_persisted": False,
        "evidence_authenticity_verified": False,
        "specialist_availability_authenticated": False,
        "model_weight_mutation": False,
        "policy_mutation": False,
        "permission_expansion": False,
    }
