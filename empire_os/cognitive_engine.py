"""Integrated, explicit-state cognitive engine over ATHENA's existing owners.

This module composes the existing perception fusion, world-state projection,
deliberative planner, specialist resolution, read-only memory retrieval,
owner-backed verification collection and decision lifecycle into one
traceable run. It keeps state only in the returned run record; continuation
is explicit through ``previous_run_state``. It never dispatches tasks, writes
memory or claims execution authority.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
from typing import Any, Mapping, Sequence

from empire_os.agi_control_plane import (
    build_frontier_task_packet,
    fuse_multimodal_perception_evidence,
)
from empire_os.astra_goal_context import ASTRA_GOAL_CONTEXT_SOURCES
from empire_os.cognitive_decision import (
    collect_owner_verification_evidence,
    evaluate_plan_decision,
)
from empire_os.cognitive_deliberation import (
    critique_and_revise,
    evaluate_options,
    generate_strategies,
)
from empire_os.cognitive_planner import build_deliberative_plan
from empire_os.cognitive_run_store import (
    CognitiveRunConflict,
    CognitiveRunNotFound,
    CognitiveRunRecoveryRequired,
    CognitiveRunRetired,
    CognitiveRunStoreError,
    FINAL_ENGINE_STATUSES,
    PROVISIONAL_ENGINE_STATUS,
)
from empire_os.cognitive_stage_leases import (
    CognitiveStageLeaseSession,
    STAGE_PLAN,
)
from empire_os.cognitive_world_state import build_cognitive_world_state
from empire_os.intelligence_context import build_intelligence_context
from empire_os.reasoning_quality import evaluate_reasoning_quality

SCHEMA_VERSION = "athena.cognitive_run.v1"
ALLOCATION_SCHEMA_VERSION = "athena.specialist_allocation.v1"
TASK_SCHEMA_VERSION = "empire_frontier_task.v1"
RUN_STATUSES = frozenset({
    "AWAITING_INPUT",
    "RETURN_FOR_CORRECTION",
    "AWAITING_INDEPENDENT_VERIFICATION",
    "PENDING_APPROVAL_REVIEW",
})
MAX_LINEAGE = 64
MAX_HISTORY = 100
MAX_RUN_REVISION = 1000
MAX_ATTENTION = 50
MAX_OBJECTIVE_INPUT_KEYS = 32

OBJECTIVE_INPUT_KEYS = frozenset({
    "task_id", "objective", "problem_statement", "task_mode", "problem_source",
    "domain_hints", "specialist_disciplines", "evidence_refs", "data_refs",
    "constraints", "acceptance_criteria", "requested_artifacts",
    "input_modalities", "output_modalities", "sensory_evidence_refs",
    "requested_audio_capabilities", "requested_affective_capabilities",
    "requested_safety_capabilities",
})


def _now(value: Any) -> str:
    if value is None:
        return datetime.now(timezone.utc).isoformat()
    if not isinstance(value, str) or not value.strip():
        raise ValueError("evaluated_at_invalid")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("evaluated_at_invalid") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("evaluated_at_must_be_timezone_aware")
    return parsed.astimezone(timezone.utc).isoformat()


def _as_list(value: Any) -> list[Any]:
    return list(value) if isinstance(value, (list, tuple)) else []


def _task_packet(packet: Any) -> dict[str, Any]:
    if not isinstance(packet, Mapping):
        raise ValueError("task_packet_invalid")
    if packet.get("schema_version") != TASK_SCHEMA_VERSION:
        raise ValueError("task_packet_schema_mismatch")
    if (
        packet.get("execution_authority") != "none"
        or packet.get("execution_performed") is not False
    ):
        raise ValueError("task_packet_authority_invalid")
    task_id = packet.get("task_id")
    objective = packet.get("objective")
    if not isinstance(task_id, str) or not task_id.strip():
        raise ValueError("task_id_invalid")
    if not isinstance(objective, str) or not objective.strip():
        raise ValueError("objective_invalid")
    return dict(packet)


def _validate_world_state(world: Any) -> dict[str, Any]:
    if not isinstance(world, Mapping):
        raise ValueError("world_state_invalid")
    if world.get("schema_version") != "athena.cognitive_world_state.v1":
        raise ValueError("world_state_schema_mismatch")
    if (
        world.get("execution_authority") != "none"
        or world.get("external_actions_performed") is not False
        or world.get("persistence_performed") is not False
    ):
        raise ValueError("world_state_authority_invalid")
    return dict(world)


def _validate_previous_state(state: Any) -> dict[str, Any]:
    if not isinstance(state, Mapping):
        raise ValueError("previous_run_state_invalid")
    if state.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("previous_run_state_schema_mismatch")
    if (
        state.get("execution_authority") != "none"
        or state.get("execution_ready") is not False
        or state.get("execution_performed") is not False
        or state.get("external_actions_performed") is not False
    ):
        raise ValueError("previous_run_state_authority_invalid")
    if state.get("status") not in RUN_STATUSES:
        raise ValueError("previous_run_state_status_invalid")
    run_id = state.get("run_id")
    if (
        not isinstance(run_id, str)
        or not run_id.startswith("athena-run:")
        or len(run_id) > 64
    ):
        raise ValueError("previous_run_state_id_invalid")
    revision = state.get("run_revision")
    if (
        isinstance(revision, bool)
        or not isinstance(revision, int)
        or revision < 1
        or revision >= MAX_RUN_REVISION
    ):
        raise ValueError("previous_run_state_revision_invalid")
    lineage = state.get("run_lineage")
    if (
        not isinstance(lineage, list)
        or not lineage
        or len(lineage) >= MAX_LINEAGE
        or lineage[-1] != run_id
        or not all(
            isinstance(item, str) and item.startswith("athena-run:")
            for item in lineage
        )
    ):
        raise ValueError("previous_run_state_lineage_invalid")
    history = state.get("run_history", [])
    if not isinstance(history, list) or len(history) > MAX_HISTORY:
        raise ValueError("previous_run_state_history_invalid")
    for row in history:
        if (
            not isinstance(row, Mapping)
            or isinstance(row.get("revision"), bool)
            or not isinstance(row.get("revision"), int)
            or row["revision"] < 1
            or not isinstance(row.get("stage"), str)
            or not isinstance(row.get("status"), str)
        ):
            raise ValueError("previous_run_state_history_invalid")
        if len(row["stage"]) > 64 or len(row["status"]) > 64:
            raise ValueError("previous_run_state_history_invalid")
    prior_stages = state.get("stages")
    if not isinstance(prior_stages, list) or len(prior_stages) > 40:
        raise ValueError("previous_run_state_stages_invalid")
    continuation = state.get("continuation_state")
    if not isinstance(continuation, Mapping):
        raise ValueError("previous_run_state_continuation_invalid")
    task = continuation.get("task_packet")
    world = continuation.get("world_state")
    _task_packet(task)
    if world is not None:
        _validate_world_state(world)
    return {
        "run_id": run_id,
        "revision": revision,
        "lineage": list(lineage),
        "history": list(history),
        "stages": list(prior_stages),
        "task_packet": dict(task),
        "world_state": None if world is None else dict(world),
    }


def _stage(stage: str, status: str, **details: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "stage": stage,
        "status": status,
        "execution_authority": "none",
    }
    row.update(details)
    return row


def _specialist_allocation(plan: Mapping[str, Any] | None) -> dict[str, Any]:
    base: dict[str, Any] = {
        "schema_version": ALLOCATION_SCHEMA_VERSION,
        "status": "NO_SELECTED_PLAN",
        "waves": [],
        "assignments": [],
        "assignment_count": 0,
        "assigned_owner_record_count": 0,
        "assigned_caller_supplied_count": 0,
        "unresolved_specialist_count": 0,
        "no_specialist_count": 0,
        "wave_count": 0,
        "parallel_preview_only": True,
        "dispatch_performed": False,
        "specialist_availability_authenticated": False,
        "authenticated_agent_count": 0,
        "reliability_history_connected": False,
        "execution_authority": "none",
        "tasks_scheduled": False,
    }
    selected = plan.get("selected_plan") if isinstance(plan, Mapping) else None
    if not isinstance(selected, Mapping):
        return base
    steps = [step for step in _as_list(selected.get("steps")) if isinstance(step, Mapping)]
    dependency_order = [
        str(item) for item in _as_list(selected.get("dependency_order"))
        if isinstance(item, str)
    ]
    by_id = {
        str(step.get("step_id")): step for step in steps
        if isinstance(step.get("step_id"), str)
    }
    ordered_ids = [step_id for step_id in dependency_order if step_id in by_id]
    for step_id in by_id:
        if step_id not in ordered_ids:
            ordered_ids.append(step_id)

    levels: dict[str, int] = {}
    for step_id in ordered_ids:
        depends_on = [
            str(dep) for dep in _as_list(by_id[step_id].get("depends_on"))
            if isinstance(dep, str)
        ]
        levels[step_id] = 1 + max(
            (levels.get(dep, 0) for dep in depends_on), default=0
        )

    waves: list[dict[str, Any]] = []
    for level in sorted(set(levels.values())):
        step_ids = [step_id for step_id in ordered_ids if levels[step_id] == level]
        side_effects = sorted({
            str(by_id[step_id].get("side_effect_class") or "none")
            for step_id in step_ids
        })
        waves.append({
            "wave": level,
            "step_ids": step_ids,
            "step_count": len(step_ids),
            "side_effect_classes": side_effects,
            "parallel_structurally_compatible": side_effects == ["none"],
            "parallel_preview_only": True,
            "dispatch_performed": False,
            "execution_authority": "none",
        })

    assignments: list[dict[str, Any]] = []
    owner_resolved = 0
    caller_resolved = 0
    unresolved = 0
    no_specialist = 0
    for step_id in ordered_ids:
        step = by_id[step_id]
        discipline = step.get("specialist_discipline")
        discipline_text = (
            discipline.strip()
            if isinstance(discipline, str) and discipline.strip()
            else None
        )
        resolution = step.get("specialist_resolution")
        resolution_row = dict(resolution) if isinstance(resolution, Mapping) else None
        if discipline_text is None:
            assignment_status = "NO_SPECIALIST_DECLARED"
            no_specialist += 1
        elif (
            resolution_row is not None
            and str(resolution_row.get("status", "")).startswith("RESOLVED")
            and resolution_row.get("owner_record_verified") is True
        ):
            assignment_status = "ASSIGNED_OWNER_RECORD_AGENT_NOT_AUTHENTICATED"
            owner_resolved += 1
        elif (
            resolution_row is not None
            and str(resolution_row.get("status", "")).startswith("RESOLVED")
        ):
            assignment_status = "ASSIGNED_CALLER_SUPPLIED_NOT_AUTHENTICATED"
            caller_resolved += 1
        else:
            assignment_status = "UNRESOLVED_SPECIALIST"
            unresolved += 1
        target = step.get("verification_target")
        assignments.append({
            "step_id": step_id,
            "wave": levels[step_id],
            "depends_on": [
                str(dep) for dep in _as_list(step.get("depends_on"))
                if isinstance(dep, str)
            ],
            "specialist_discipline": discipline_text,
            "specialist_resolution": resolution_row,
            "assignment_status": assignment_status,
            "required_capabilities": [
                str(item) for item in _as_list(step.get("required_capabilities"))
                if isinstance(item, str)
            ],
            "side_effect_class": step.get("side_effect_class"),
            "verification_target": dict(target) if isinstance(target, Mapping) else None,
            "dispatched": False,
            "execution_authority": "none",
        })

    base.update({
        "status": "STRUCTURALLY_ALLOCATED_NOT_DISPATCHED",
        "waves": waves,
        "assignments": assignments,
        "assignment_count": len(assignments),
        "assigned_owner_record_count": owner_resolved,
        "assigned_caller_supplied_count": caller_resolved,
        "unresolved_specialist_count": unresolved,
        "no_specialist_count": no_specialist,
        "wave_count": len(waves),
    })
    return base


def _run_digest(payload: Mapping[str, Any]) -> str:
    canonical = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    )
    return sha256(canonical.encode("utf-8")).hexdigest()


def run_cognitive_engine(
    *,
    task_packet: Mapping[str, Any] | None = None,
    objective_input: Mapping[str, Any] | None = None,
    options: Sequence[Mapping[str, Any]] | None = None,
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
    memory_source: str = "owners",
    memory_tenant_id: str | None = None,
    astra_goal_source: str = "none",
    verification_evidence: Sequence[Mapping[str, Any]] = (),
    verification_evidence_source: str = "caller_supplied",
    completion_snapshot: Mapping[str, Any] | None = None,
    previous_run_state: Mapping[str, Any] | None = None,
    inference_service: Any | None = None,
    run_store: Any | None = None,
    tenant_id: str | None = None,
    checkpoint_expected_version: int | None = None,
    cognitive_run_id: str | None = None,
    request_idempotency_key: str | None = None,
    stage_lease_seconds: int = 300,
    stage_heartbeat_interval_seconds: int | None = None,
    stage_worker_id: str | None = None,
) -> dict[str, Any]:
    """Run or continue one explicit-state ATHENA cognitive lifecycle.

    All inputs and returned state remain caller-visible data. By default no
    task is dispatched, no memory or run state is written and no authority is
    granted. When an explicit ``run_store`` and ``tenant_id`` are supplied,
    the returned record is durably checkpointed through that adapter without
    granting execution or approval authority.
    """
    timestamp = _now(evaluated_at)
    previous = (
        None
        if previous_run_state is None
        else _validate_previous_state(previous_run_state)
    )
    store_enabled = run_store is not None
    tenant_value: str | None = None
    if tenant_id is not None:
        if not isinstance(tenant_id, str) or not tenant_id.strip():
            raise ValueError("tenant_id_required")
        tenant_value = tenant_id.strip()
        if len(tenant_value) > 256:
            raise ValueError("tenant_id_too_long")
    if store_enabled:
        if not callable(getattr(run_store, "append_checkpoint", None)) or not callable(
            getattr(run_store, "load_latest", None)
        ):
            raise ValueError("run_store_invalid")
        if tenant_value is None:
            raise ValueError("tenant_id_required")
        if checkpoint_expected_version is not None and (
            isinstance(checkpoint_expected_version, bool)
            or not isinstance(checkpoint_expected_version, int)
            or checkpoint_expected_version < 0
        ):
            raise ValueError("checkpoint_expected_version_invalid")
        if cognitive_run_id is not None and (
            not isinstance(cognitive_run_id, str)
            or not cognitive_run_id.startswith("athena-crun:")
            or len(cognitive_run_id) > 64
        ):
            raise ValueError("cognitive_run_id_invalid")
        if request_idempotency_key is not None and (
            not isinstance(request_idempotency_key, str)
            or not request_idempotency_key.strip()
            or len(request_idempotency_key) > 256
        ):
            raise ValueError("request_idempotency_key_invalid")
        if (
            isinstance(stage_lease_seconds, bool)
            or not isinstance(stage_lease_seconds, int)
            or stage_lease_seconds < 30
            or stage_lease_seconds > 3600
        ):
            raise ValueError("stage_lease_seconds_invalid")
        if stage_heartbeat_interval_seconds is None:
            heartbeat_interval_seconds = max(1, stage_lease_seconds // 3)
        elif (
            isinstance(stage_heartbeat_interval_seconds, bool)
            or not isinstance(stage_heartbeat_interval_seconds, int)
            or stage_heartbeat_interval_seconds < 1
            or stage_heartbeat_interval_seconds >= stage_lease_seconds
        ):
            raise ValueError("stage_heartbeat_interval_seconds_invalid")
        else:
            heartbeat_interval_seconds = stage_heartbeat_interval_seconds
        if stage_worker_id is None:
            resolved_worker_id = f"athena-engine:{agent_id}"[:256]
        elif (
            not isinstance(stage_worker_id, str)
            or not stage_worker_id.strip()
            or len(stage_worker_id.strip()) > 256
        ):
            raise ValueError("stage_worker_id_invalid")
        else:
            resolved_worker_id = stage_worker_id.strip()
    else:
        heartbeat_interval_seconds = 100
        resolved_worker_id = f"athena-engine:{agent_id}"[:256]
    if inference_service is not None and not callable(
        getattr(inference_service, "structured_complete", None)
    ):
        raise ValueError("inference_service_invalid")
    inference_enabled = inference_service is not None
    inference_source = (
        None
        if inference_service is None
        else str(getattr(inference_service, "source", "unknown"))[:64]
    )
    intelligence_context: dict[str, Any] | None = None
    strategy_generation: dict[str, Any] | None = None
    comparative_evaluation: dict[str, Any] | None = None
    adversarial_critique: dict[str, Any] | None = None
    plan_revision: dict[str, Any] | None = None
    inference_calls: list[dict[str, Any]] = []
    inference_attempted = False

    def note_inference(stage: str, record: Mapping[str, Any] | None) -> bool:
        if not isinstance(record, Mapping):
            return False
        inference = record.get("inference")
        if not isinstance(inference, Mapping):
            return False
        provenance = inference.get("provenance")
        provenance = provenance if isinstance(provenance, Mapping) else {}
        inference_calls.append({
            "stage": stage,
            "trace_id": inference.get("trace_id"),
            "status": record.get("status") or inference.get("status"),
            "inference_status": inference.get("status"),
            "failure_class": (
                record.get("failure_class") or inference.get("failure_class")
            ),
            "schema_name": inference.get("schema_name"),
            "provider": provenance.get("provider"),
            "model_id": provenance.get("model_id"),
            "model": provenance.get("model"),
            "model_version": provenance.get("model_version"),
            "backend_source": provenance.get("source"),
            "attempt_count": inference.get("attempt_count"),
            "repair_attempts": inference.get("repair_attempts"),
            "latency_ms": inference.get("latency_ms"),
        })
        return int(inference.get("attempt_count") or 0) > 0

    if not isinstance(astra_goal_source, str):
        raise ValueError("unsupported_astra_goal_source")
    astra_goal_source = astra_goal_source.strip().lower() or "none"
    if astra_goal_source not in ASTRA_GOAL_CONTEXT_SOURCES:
        raise ValueError("unsupported_astra_goal_source")
    if verification_evidence_source not in {"caller_supplied", "owners"}:
        raise ValueError("unsupported_verification_evidence_source")
    evidence_rows = list(verification_evidence or [])
    if verification_evidence_source == "owners" and evidence_rows:
        raise ValueError("ambiguous_verification_evidence_sources")
    if verification_evidence_source == "caller_supplied" and completion_snapshot is not None:
        raise ValueError("ambiguous_verification_evidence_sources")
    if completion_snapshot is not None and not isinstance(completion_snapshot, Mapping):
        raise ValueError("completion_snapshot_invalid")

    if task_packet is not None and objective_input is not None:
        raise ValueError("ambiguous_task_intake")
    if objective_input is not None:
        if not isinstance(objective_input, Mapping):
            raise ValueError("objective_input_invalid")
        if len(objective_input) > MAX_OBJECTIVE_INPUT_KEYS:
            raise ValueError("objective_input_invalid")
        unknown_keys = sorted(set(objective_input) - OBJECTIVE_INPUT_KEYS)
        if unknown_keys:
            raise ValueError(f"objective_input_unknown_fields:{unknown_keys}")
        try:
            packet = build_frontier_task_packet(**dict(objective_input))
        except TypeError:
            raise ValueError("objective_input_invalid") from None
    elif task_packet is not None:
        packet = dict(task_packet)
    elif previous is not None:
        packet = dict(previous["task_packet"])
    else:
        raise ValueError("task_packet_or_objective_input_required")
    packet = _task_packet(packet)
    if previous is not None and _run_digest(packet) != _run_digest(previous["task_packet"]):
        raise ValueError("previous_run_state_task_mismatch")

    previous_ref = None
    if isinstance(previous_run_state, Mapping):
        candidate_ref = previous_run_state.get("durable_checkpoint")
        if isinstance(candidate_ref, Mapping):
            previous_ref = candidate_ref
    request_input_digest = _run_digest({
        "task_packet": packet,
        "options": list(options or []),
        "observations": list(observations or []),
        "fusion_result": fusion_result,
        "world_state": world_state,
        "available_specialists": list(available_specialists or []),
        "granted_capabilities": list(granted_capabilities or []),
        "authority_mode": authority_mode,
        "approval_present": approval_present,
        "agent_id": agent_id,
        "evaluated_at": evaluated_at,
        "source_reliability": source_reliability,
        "specialist_source": specialist_source,
        "memory_source": memory_source,
        "memory_tenant_id": memory_tenant_id,
        "astra_goal_source": astra_goal_source,
        "verification_evidence": list(verification_evidence or []),
        "verification_evidence_source": verification_evidence_source,
        "completion_snapshot": completion_snapshot,
        "previous_run": (
            None
            if previous is None
            else {
                "run_id": previous["run_id"],
                "revision": previous["revision"],
                "durable_checkpoint": (
                    None
                    if previous_ref is None
                    else {
                        "cognitive_run_id": previous_ref.get("cognitive_run_id"),
                        "checkpoint_version": previous_ref.get("checkpoint_version"),
                        "checkpoint_digest": previous_ref.get("checkpoint_digest"),
                    }
                ),
            }
        ),
        "inference_source": inference_source,
        "inference_service_type": (
            None
            if inference_service is None
            else type(inference_service).__name__
        ),
    })

    obs_rows = list(observations or [])
    if world_state is not None and (obs_rows or fusion_result is not None):
        raise ValueError("ambiguous_world_state_inputs")
    if obs_rows and fusion_result is not None:
        raise ValueError("ambiguous_fusion_inputs")
    if len(obs_rows) > 500:
        raise ValueError("observations_limit_exceeded")
    option_rows = list(options or [])
    if len(option_rows) > 50:
        raise ValueError("options_limit_exceeded")
    specialits = list(available_specialists or [])
    if len(specialits) > 100:
        raise ValueError("available_specialists_limit_exceeded")
    grants = list(granted_capabilities or [])
    if len(grants) > 50:
        raise ValueError("granted_capabilities_limit_exceeded")

    capabilities_used = ["agi_control_plane.build_frontier_task_packet"] if objective_input is not None else []

    fusion_trace: dict[str, Any] | None = None
    world: dict[str, Any] | None = None
    perception_status = "NOT_SUPPLIED"
    fusion_payload: Mapping[str, Any] | None = None

    prior_history: list[dict[str, Any]] = []
    parent_run_id: str | None = None
    lineage: list[str] = []
    revision = 1
    if previous is not None:
        parent_run_id = previous["run_id"]
        revision = previous["revision"] + 1
        lineage = list(previous["lineage"])
        prior_history = list(previous["history"])
        for row in previous["stages"]:
            if isinstance(row, Mapping):
                prior_history.append({
                    "revision": previous["revision"],
                    "stage": str(row.get("stage", ""))[:64],
                    "status": str(row.get("status", ""))[:64],
                })
        prior_history = prior_history[-MAX_HISTORY:]

    stage_session: CognitiveStageLeaseSession | None = None
    persistent_engine_run_id: str | None = None
    reused_provisional_checkpoint: dict[str, Any] | None = None
    if store_enabled:
        resolved_run_id = cognitive_run_id
        if resolved_run_id is None and previous_ref is not None:
            ref_run_id = previous_ref.get("cognitive_run_id")
            if isinstance(ref_run_id, str) and ref_run_id.startswith("athena-crun:"):
                resolved_run_id = ref_run_id
        if resolved_run_id is None:
            make_run_id = getattr(run_store, "make_run_id", None)
            discriminator = request_idempotency_key or request_input_digest
            if callable(make_run_id):
                resolved_run_id = make_run_id(
                    tenant_value or "", packet["task_id"], discriminator
                )
            else:
                resolved_run_id = "athena-crun:" + _run_digest({
                    "tenant_id": tenant_value,
                    "task_id": packet["task_id"],
                    "discriminator": discriminator,
                })[:32]
        persistent_engine_run_id = "athena-run:" + _run_digest({
            "tenant_id": tenant_value,
            "task_id": packet["task_id"],
            "revision": revision,
            "parent_run_id": parent_run_id,
            "discriminator": request_idempotency_key or request_input_digest,
        })[:32]
        if checkpoint_expected_version is not None:
            base_expected_version = checkpoint_expected_version
        elif previous_ref is not None:
            ref_version = previous_ref.get("checkpoint_version")
            if isinstance(ref_version, bool) or not isinstance(ref_version, int):
                raise ValueError("previous_checkpoint_ref_invalid")
            base_expected_version = ref_version
        else:
            base_expected_version = 0
        try:
            latest_existing = run_store.load_latest(resolved_run_id, tenant_value)
        except CognitiveRunNotFound:
            latest_existing = None
        if latest_existing is not None:
            lifecycle = latest_existing["lifecycle_state"]
            if lifecycle == "RETIRED":
                raise CognitiveRunRetired("cognitive_run_retired")
            if lifecycle == "RECOVERY_REQUIRED":
                raise CognitiveRunRecoveryRequired("cognitive_run_recovery_required")
            existing_record = latest_existing["engine_record"]
            if existing_record.get("status") == PROVISIONAL_ENGINE_STATUS:
                recovery_state = latest_existing.get("recovery_state") or {}
                if (
                    lifecycle == "ACTIVE"
                    and recovery_state.get("state") == "RECONCILED"
                    and recovery_state.get("resolution") == "CONFIRMED_NOT_COMPLETED"
                    and existing_record.get("request_input_digest")
                    == request_input_digest
                    and existing_record.get("run_revision") == revision
                ):
                    restart = run_store.restart_reconciled_provisional_run(
                        resolved_run_id,
                        tenant_value,
                        latest_existing["checkpoint_version"],
                        existing_record,
                        recorded_at=timestamp,
                    )
                    reused_provisional_checkpoint = restart["checkpoint"]
                else:
                    raise CognitiveRunConflict("provisional_run_requires_recovery")
            elif existing_record.get("status") in FINAL_ENGINE_STATUSES:
                exact_replay = (
                    existing_record.get("request_input_digest")
                    == request_input_digest
                    and latest_existing.get("request_idempotency_key")
                    == request_idempotency_key
                    and existing_record.get("run_revision") == revision
                )
                if exact_replay:
                    persisted = json.loads(
                        json.dumps(dict(existing_record), sort_keys=True)
                    )
                    persisted["persistence_performed"] = True
                    boundaries = dict(persisted.get("capability_boundaries") or {})
                    boundaries["durable_run_store_connected"] = True
                    boundaries["durable_run_store_schema"] = (
                        "athena.cognitive_run_store.v1"
                    )
                    boundaries["execution_authority"] = "none"
                    persisted["capability_boundaries"] = boundaries
                    used = list(persisted.get("capabilities_used") or [])
                    if "cognitive_run_store.FileCognitiveRunStore" not in used:
                        used.append("cognitive_run_store.FileCognitiveRunStore")
                    persisted["capabilities_used"] = used
                    persisted["durable_checkpoint"] = {
                        "schema_version": "athena.cognitive_run_checkpoint_ref.v1",
                        "cognitive_run_id": resolved_run_id,
                        "checkpoint_version": latest_existing["checkpoint_version"],
                        "checkpoint_ref": latest_existing.get("checkpoint_ref")
                        or run_store._reference(
                            tenant_value,
                            resolved_run_id,
                            latest_existing["checkpoint_version"],
                        ),
                        "checkpoint_digest": latest_existing["checkpoint_digest"],
                        "lifecycle_state": lifecycle,
                        "created": False,
                        "idempotent_replay": True,
                        "stage_lease_count": (
                            persisted.get("stage_lease_summary") or {}
                        ).get("lease_count"),
                        "execution_authority": "none",
                    }
                    return persisted
                if previous is not None and revision == latest_existing["engine_run_revision"] + 1:
                    if (
                        checkpoint_expected_version is not None
                        and checkpoint_expected_version != latest_existing["checkpoint_version"]
                    ):
                        raise CognitiveRunConflict("stale_checkpoint_version")
                    expected_version = latest_existing["checkpoint_version"]
                else:
                    raise CognitiveRunConflict("stale_checkpoint_version")
        else:
            if base_expected_version != 0:
                raise CognitiveRunConflict("checkpoint_version_gap")
            expected_version = 0
        provisional_record = {
            "schema_version": SCHEMA_VERSION,
            "generated_at": timestamp,
            "task_id": packet["task_id"],
            "objective": packet["objective"],
            "run_revision": revision,
            "parent_run_id": parent_run_id,
            "run_id": persistent_engine_run_id,
            "run_lineage": [*lineage, persistent_engine_run_id][-MAX_LINEAGE:],
            "status": PROVISIONAL_ENGINE_STATUS,
            "stages": [
                _stage(stage_name, "PLANNED") for stage_name in STAGE_PLAN
            ],
            "task_packet": packet,
            "continuation_state": {
                "task_packet": packet,
                "world_state": None,
            },
            "request_input_digest": request_input_digest,
            "execution_ready": False,
            "execution_authority": "none",
            "execution_performed": False,
            "tasks_dispatched": False,
            "tasks_scheduled": False,
            "memory_write_performed": False,
            "persistence_performed": False,
            "external_actions_performed": False,
            "raw_media_persisted": False,
            "private_chain_of_thought_persisted": False,
            "approval_granted": False,
            "policy_mutation": False,
            "permission_expansion": False,
            "production_promotion_allowed": False,
        }
        if reused_provisional_checkpoint is not None:
            provisional_checkpoint = reused_provisional_checkpoint
            persisted_provisional = provisional_checkpoint["engine_record"]
        else:
            initialized = run_store.append_checkpoint(
                resolved_run_id,
                tenant_value,
                expected_version,
                provisional_record,
                lifecycle_state="ACTIVE",
                idempotency_key=request_idempotency_key,
                recorded_at=timestamp,
            )
            provisional_checkpoint = initialized["checkpoint"]
            persisted_provisional = provisional_checkpoint["engine_record"]

        def _lease_time() -> str:
            if getattr(run_store, "_clock", None) is not None:
                return run_store.current_time(None)
            if evaluated_at is not None:
                return timestamp
            current_time = getattr(run_store, "current_time", None)
            if callable(current_time):
                return current_time(None)
            return timestamp

        stage_session = CognitiveStageLeaseSession(
            run_store,
            tenant_id=tenant_value,
            cognitive_run_id=resolved_run_id,
            provisional_record=persisted_provisional,
            checkpoint_version=provisional_checkpoint["checkpoint_version"],
            worker_id=resolved_worker_id,
            lease_seconds=stage_lease_seconds,
            heartbeat_interval_seconds=heartbeat_interval_seconds,
            clock=_lease_time,
        )

    def _begin_stage(name: str) -> dict[str, Any] | None:
        if stage_session is None:
            return None
        return stage_session.begin(name)

    def _accept_stage(
        token: Mapping[str, Any] | None, stage_row: Mapping[str, Any]
    ) -> None:
        if stage_session is not None:
            stage_session.accept(token or {}, stage_row)

    def _run_leased_stage(
        tokens: Any, func: Any, *args: Any, **kwargs: Any
    ) -> Any:
        if stage_session is None:
            return func(*args, **kwargs)
        return stage_session.run_with_heartbeat(tokens, func, *args, **kwargs)

    def finish(
        *,
        run_status: str,
        stages: list[dict[str, Any]],
        plan: Mapping[str, Any] | None = None,
        decision: Mapping[str, Any] | None = None,
        allocation: Mapping[str, Any] | None = None,
        owner_collection: Mapping[str, Any] | None = None,
        next_required_inputs: list[dict[str, Any]] | None = None,
        attention: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        if run_status not in RUN_STATUSES:
            raise ValueError("run_status_invalid")
        model_inference_record = None
        if inference_service is not None:
            model_inference_record = {
                "status": "PERFORMED" if inference_attempted else "NOT_PERFORMED",
                "backend_source": inference_source,
                "test_fixture_used": inference_source == "test_fixture",
                "live_inference_performed": bool(
                    inference_attempted and inference_source == "live_gateway"
                ),
                "call_count": len(inference_calls),
                "calls": list(inference_calls),
                "service_health": (
                    inference_service.health()
                    if callable(getattr(inference_service, "health", None))
                    else None
                ),
                "service_metrics": (
                    inference_service.metrics()
                    if callable(getattr(inference_service, "metrics", None))
                    else None
                ),
                "advisory_only": True,
                "execution_authority": "none",
            }
        deliberation_record = None
        if inference_service is not None:
            deliberation_record = {
                "schema_version": "athena.cognitive_deliberation.v1",
                "strategy_generation": strategy_generation,
                "comparative_evaluation": comparative_evaluation,
                "adversarial_critique": adversarial_critique,
                "plan_revision": plan_revision,
                "advisory_only": True,
                "model_output_is_unverified": True,
                "execution_authority": "none",
            }
        reasoning_quality_token = _begin_stage("reasoning_quality_evaluation")
        reasoning_quality = evaluate_reasoning_quality(
            task_packet=packet,
            plan=plan,
            decision=decision,
            deliberation=deliberation_record,
            world_state=world,
            model_inference=model_inference_record,
            evaluated_at=timestamp,
        )
        capabilities_used.append("reasoning_quality.evaluate_reasoning_quality")
        reasoning_quality_row = _stage(
            "reasoning_quality_evaluation",
            reasoning_quality["quality_state"],
            overall_score=reasoning_quality["overall_score"],
            advisory_only=True,
            affects_decision_or_gates=False,
        )
        stages.append(reasoning_quality_row)
        _accept_stage(reasoning_quality_token, reasoning_quality_row)
        attention_rows = list(attention or [])
        if reasoning_quality["quality_state"] in {"WEAK", "INSUFFICIENT"}:
            attention_rows.append({
                "priority": 35,
                "code": "reasoning_quality_low",
                "stage": "reasoning_quality_evaluation",
                "detail": reasoning_quality["quality_state"],
                "requires": "review_reasoning_quality_actions",
            })
        attention_rows.sort(key=lambda row: (
            -row["priority"], row["code"], str(row.get("detail", ""))
        ))
        record = {
            "schema_version": SCHEMA_VERSION,
            "generated_at": timestamp,
            "task_id": packet["task_id"],
            "objective": packet["objective"],
            "run_revision": revision,
            "parent_run_id": parent_run_id,
            "status": run_status,
            "next_required_inputs": list(next_required_inputs or []),
            "stages": stages,
            "run_history": prior_history,
            "attention_required": attention_rows[:MAX_ATTENTION],
            "task_packet": packet,
            "fusion_trace": fusion_trace,
            "world_state": world,
            "world_state_trace": (
                None
                if world is None
                else {
                    "world_state_ref": world.get("world_state_ref"),
                    "state": world.get("state"),
                    "conflict_count": len(_as_list(world.get("conflicts"))),
                    "generated_at": world.get("generated_at"),
                    "source_evaluated_at": world.get("source_evaluated_at"),
                    "hypotheses_are_not_verified_truth": True,
                    "execution_authority": "none",
                }
            ),
            "plan": plan,
            "memory_retrieval": (
                None if plan is None else plan.get("memory_retrieval")
            ),
            "astra_goal_source": astra_goal_source,
            "astra_goal_context": (
                None if plan is None else plan.get("astra_goal_context")
            ),
            "astra_goal_context_trace": (
                None if plan is None else plan.get("astra_goal_context_trace")
            ),
            "intelligence_context": intelligence_context,
            "model_inference": model_inference_record,
            "specialist_allocation": allocation,
            "decision": decision,
            "owner_verification_evidence": owner_collection,
            "deliberation": deliberation_record,
            "reasoning_quality": reasoning_quality,
            "experience_record": {
                "status": "NOT_RECORDED",
                "reason": "verified_outcome_owner_not_connected",
                "durable_memory_write_performed": False,
                "requires_verified_outcome": True,
                "execution_authority": "none",
            },
            "capability_boundaries": {
                "authenticated_worker_identity_connected": False,
                "warden_governor_capability_grant_connected": False,
                "canonical_external_memory_owners_connected": False,
                "local_memory_owners_connected": memory_source == "owners",
                "astra_goal_context_adapter_enabled": (
                    astra_goal_source == "owners"
                ),
                "astra_goal_context_available": bool(
                    isinstance(
                        None if plan is None else plan.get(
                            "astra_goal_context_trace"
                        ),
                        Mapping,
                    )
                    and (
                        plan.get("astra_goal_context_trace") or {}
                    ).get("status") == "AVAILABLE"
                ),
                "owner_collected_verification_connected": (
                    verification_evidence_source == "owners"
                ),
                "cryptographic_receipt_authority_connected": False,
                "reliability_history_connected": False,
                "model_inference_performed": inference_attempted,
                "model_inference_connected": inference_enabled,
                "model_inference_source": inference_source,
                "execution_dispatch_connected": False,
                "approval_gate_status": (
                    "NOT_REACHED"
                    if decision is None
                    else (decision.get("approval_gate") or {}).get("state")
                ),
                "execution_authority": "none",
            },
            "capabilities_used": capabilities_used,
            "continuation_state": {
                "task_packet": packet,
                "world_state": world,
            },
            "execution_ready": False,
            "execution_authority": "none",
            "execution_performed": False,
            "tasks_dispatched": False,
            "tasks_scheduled": False,
            "memory_write_performed": False,
            "persistence_performed": False,
            "external_actions_performed": False,
            "model_inference_performed": inference_attempted,
            "raw_media_persisted": False,
            "private_chain_of_thought_persisted": False,
            "specialist_availability_authenticated": False,
            "evidence_authenticity_verified": False,
            "approval_granted": False,
            "policy_mutation": False,
            "permission_expansion": False,
            "production_promotion_allowed": False,
        }
        if store_enabled:
            assert stage_session is not None
            lease_summary = stage_session.summary()
            if not lease_summary["all_planned_stages_completed"]:
                raise CognitiveRunStoreError("stage_leases_incomplete")
            record["stage_lease_summary"] = lease_summary
            record["request_input_digest"] = request_input_digest
        digest_payload = {
            "task_id": packet["task_id"],
            "generated_at": timestamp,
            "parent_run_id": parent_run_id,
            "revision": revision,
            "status": run_status,
            "plan_digest": None if plan is None else plan.get("plan_digest"),
            "decision_digest": (
                None if decision is None else decision.get("decision_digest")
            ),
            "allocation_status": (
                None if allocation is None else allocation.get("status")
            ),
        }
        if store_enabled:
            run_id = str(persistent_engine_run_id)
        else:
            run_id = f"athena-run:{_run_digest(digest_payload)[:32]}"
        record["run_id"] = run_id
        record["run_lineage"] = [*lineage, run_id][-MAX_LINEAGE:]
        if not store_enabled:
            return record
        assert stage_session is not None
        if record["status"] == "COMPLETED":
            lifecycle_state = "COMPLETED"
        elif record["status"] == "PENDING_APPROVAL_REVIEW":
            lifecycle_state = "PENDING_APPROVAL"
        else:
            lifecycle_state = "ACTIVE"
        result = run_store.append_checkpoint(
            resolved_run_id,
            tenant_value,
            stage_session.checkpoint_version,
            record,
            lifecycle_state=lifecycle_state,
            idempotency_key=request_idempotency_key,
            recorded_at=record["generated_at"],
        )
        checkpoint = result["checkpoint"]
        persisted = dict(checkpoint["engine_record"])
        persisted["persistence_performed"] = True
        boundaries = dict(persisted.get("capability_boundaries") or {})
        boundaries["durable_run_store_connected"] = True
        boundaries["durable_run_store_schema"] = "athena.cognitive_run_store.v1"
        boundaries["execution_authority"] = "none"
        persisted["capability_boundaries"] = boundaries
        used = list(persisted.get("capabilities_used") or [])
        if "cognitive_run_store.FileCognitiveRunStore" not in used:
            used.append("cognitive_run_store.FileCognitiveRunStore")
        persisted["capabilities_used"] = used
        persisted["durable_checkpoint"] = {
            "schema_version": "athena.cognitive_run_checkpoint_ref.v1",
            "cognitive_run_id": resolved_run_id,
            "checkpoint_version": checkpoint["checkpoint_version"],
            "checkpoint_ref": result["checkpoint_ref"],
            "checkpoint_digest": checkpoint["checkpoint_digest"],
            "lifecycle_state": checkpoint["lifecycle_state"],
            "created": bool(result.get("created")),
            "idempotent_replay": bool(result.get("idempotent_replay")),
            "stage_lease_count": lease_summary["lease_count"],
            "execution_authority": "none",
        }
        return persisted

    stages: list[dict[str, Any]] = []

    intake_token = _begin_stage("intake")
    intake_row = _stage("intake", "COMPLETED", task_id=packet["task_id"])
    stages.append(intake_row)
    _accept_stage(intake_token, intake_row)

    perception_token = _begin_stage("perception_fusion")
    if obs_rows:
        fusion_payload = fuse_multimodal_perception_evidence(
            obs_rows,
            evaluated_at=timestamp,
            source_reliability=source_reliability,
        )
        fusion_trace = {
            "schema_version": fusion_payload.get("schema_version"),
            "fusion_digest": _run_digest(fusion_payload),
            "observation_count": len(obs_rows),
            "execution_authority": "none",
        }
        perception_status = "COMPLETED"
        capabilities_used.append(
            "agi_control_plane.fuse_multimodal_perception_evidence"
        )
    elif fusion_result is not None:
        fusion_payload = fusion_result
        fusion_trace = {
            "schema_version": fusion_result.get("schema_version"),
            "fusion_digest": _run_digest(fusion_result),
            "observation_count": None,
            "execution_authority": "none",
        }
        perception_status = "COMPLETED"
    elif world_state is not None:
        perception_status = "SUPPLIED_WORLD_STATE"
    elif previous is not None and previous["world_state"] is not None:
        perception_status = "REUSED_FROM_PREVIOUS_REVISION"
    perception_row = _stage(
        "perception_fusion",
        perception_status,
        observation_count=len(obs_rows),
        fusion_trace_present=fusion_trace is not None,
    )
    stages.append(perception_row)
    _accept_stage(perception_token, perception_row)

    world_token = _begin_stage("world_state_projection")
    if world_state is not None:
        world = _validate_world_state(world_state)
    elif fusion_payload is not None:
        world = build_cognitive_world_state(fusion_payload, generated_at=timestamp)
        capabilities_used.append(
            "cognitive_world_state.build_cognitive_world_state"
        )
    elif previous is not None and previous["world_state"] is not None:
        world = dict(previous["world_state"])
    world_row = _stage(
        "world_state_projection",
        "SUPPLIED" if world is not None else "NOT_SUPPLIED",
        world_state_state=None if world is None else world.get("state"),
        conflict_count=(
            0 if world is None else len(_as_list(world.get("conflicts")))
        ),
    )
    stages.append(world_row)
    _accept_stage(world_token, world_row)

    if inference_enabled:
        intelligence_token = _begin_stage("intelligence_context_assembly")
        intelligence_context = build_intelligence_context(
            packet, world_state=world
        )
        capabilities_used.append("intelligence_context.build_intelligence_context")
        capabilities_used.append("model_inference.ModelInferenceService")
        intelligence_row = _stage(
            "intelligence_context_assembly",
            "COMPLETED",
            section_count=len(intelligence_context["sections"]),
            item_count=intelligence_context["item_count"],
            estimated_tokens=intelligence_context["estimated_tokens"],
            truncated=intelligence_context["truncated"],
            omitted_item_count=intelligence_context["omitted_item_count"],
            world_state_hypotheses_are_verified_truth=False,
            context_digest=intelligence_context["context_digest"],
        )
        stages.append(intelligence_row)
        _accept_stage(intelligence_token, intelligence_row)
        reserved_option_ids = {
            str(row.get("option_id"))
            for row in option_rows
            if isinstance(row, Mapping) and row.get("option_id") is not None
        }
        max_generated = max(0, min(4, 50 - len(option_rows)))
        hypothesis_token = _begin_stage("hypothesis_generation")
        if max_generated > 0:
            strategy_generation = generate_strategies(
                inference_service,
                task_packet=packet,
                context=intelligence_context,
                world_state=world,
                granted_capabilities=grants,
                reserved_option_ids=reserved_option_ids,
                max_options=max_generated,
            )
            capabilities_used.append("cognitive_deliberation.generate_strategies")
            if note_inference("strategy_generation", strategy_generation):
                inference_attempted = True
            generated_options = list(strategy_generation.get("options") or [])
            strategy_status = str(strategy_generation.get("status") or "UNKNOWN")
        else:
            strategy_generation = {
                "schema_version": "athena.strategy_generation.v1",
                "status": "SKIPPED_OPTION_LIMIT",
                "failure_class": None,
                "options": [],
                "rejected_options": [],
                "rejected_option_count": 0,
                "hypotheses": [],
                "assumptions": [],
                "missing_information": [],
                "confidence": None,
                "inference": None,
                "execution_authority": "none",
            }
            generated_options = []
            strategy_status = "SKIPPED_OPTION_LIMIT"
        stage_inference_status = (
            "COMPLETED" if strategy_status == "COMPLETED" else strategy_status
        )
        hypothesis_row = _stage(
            "hypothesis_generation",
            stage_inference_status,
            hypothesis_count=len(strategy_generation.get("hypotheses") or []),
            failure_class=strategy_generation.get("failure_class"),
            model_generated=True,
            unverified=True,
        )
        stages.append(hypothesis_row)
        _accept_stage(hypothesis_token, hypothesis_row)
        strategy_token = _begin_stage("strategy_generation")
        strategy_row = _stage(
            "strategy_generation",
            stage_inference_status,
            option_count=len(generated_options),
            rejected_option_count=len(
                strategy_generation.get("rejected_options") or []
            ),
            failure_class=strategy_generation.get("failure_class"),
            model_generated=True,
            unverified=True,
        )
        stages.append(strategy_row)
        _accept_stage(strategy_token, strategy_row)
        option_rows = option_rows + generated_options
    else:
        for name in (
            "intelligence_context_assembly",
            "hypothesis_generation",
            "strategy_generation",
        ):
            token = _begin_stage(name)
            row = _stage(
                name, "NOT_PERFORMED", reason="inference_service_not_supplied"
            )
            stages.append(row)
            _accept_stage(token, row)

    if not option_rows:
        for name in (
            "memory_retrieval", "option_deliberation", "planning",
            "comparative_evaluation", "adversarial_critique",
            "planning_revision", "specialist_allocation",
            "metacognitive_review", "independent_verification", "decision",
            "approval_gate", "experience_record",
        ):
            token = _begin_stage(name)
            status = (
                "AWAITING_INPUT" if name == "option_deliberation" else "NOT_PERFORMED"
            )
            row = _stage(name, status)
            stages.append(row)
            _accept_stage(token, row)
        attention: list[dict[str, Any]] = [{
            "priority": 100,
            "code": "missing_candidate_options",
            "stage": "option_deliberation",
            "detail": "candidate_plan_options_required",
            "requires": "options",
        }]
        inference_failed_without_options = bool(
            inference_enabled
            and strategy_generation is not None
            and strategy_generation.get("status")
            not in {"COMPLETED", "SKIPPED_OPTION_LIMIT"}
        )
        if inference_failed_without_options:
            failure_status = str(strategy_generation.get("status") or "UNKNOWN")
            attention.append({
                "priority": 95,
                "code": (
                    "model_inference_unavailable"
                    if failure_status == "UNAVAILABLE"
                    else "model_inference_invalid_output"
                ),
                "stage": "strategy_generation",
                "detail": str(
                    strategy_generation.get("failure_class") or failure_status
                )[:120],
                "requires": "caller_options_or_repaired_inference",
            })
        if world is not None and len(_as_list(world.get("conflicts"))) > 0:
            attention.append({
                "priority": 85,
                "code": "world_state_conflicts_unresolved",
                "stage": "world_state_projection",
                "detail": len(_as_list(world.get("conflicts"))),
            })
        if (
            strategy_generation is not None
            and strategy_generation.get("status") == "COMPLETED"
            and int(strategy_generation.get("rejected_option_count") or 0) > 0
        ):
            attention.append({
                "priority": 75,
                "code": "model_generated_options_rejected",
                "stage": "strategy_generation",
                "detail": int(
                    strategy_generation.get("rejected_option_count") or 0
                ),
            })
        attention.sort(key=lambda row: (-row["priority"], row["code"]))
        return finish(
            run_status="AWAITING_INPUT",
            stages=stages,
            next_required_inputs=[{
                "input": "options",
                "reason": (
                    "model_inference_failed_and_no_options"
                    if inference_failed_without_options
                    else "candidate_plan_options_required"
                ),
                "previous_run_id": parent_run_id,
            }],
            attention=attention,
        )

    memory_token = _begin_stage("memory_retrieval")
    option_token = _begin_stage("option_deliberation")
    planning_token = _begin_stage("planning")
    plan = _run_leased_stage(
        (memory_token, option_token, planning_token),
        build_deliberative_plan,
        packet,
        option_rows,
        world_state=world,
        available_specialists=specialits,
        granted_capabilities=grants,
        authority_mode=authority_mode,
        approval_present=approval_present,
        agent_id=agent_id,
        evaluated_at=timestamp,
        specialist_source=specialist_source,
        memory_source=memory_source,
        memory_tenant_id=memory_tenant_id,
        memory_retrieved_at=timestamp,
        astra_goal_source=astra_goal_source,
    )
    capabilities_used.append("cognitive_planner.build_deliberative_plan")
    if memory_source == "owners":
        capabilities_used.append("memory_retrieval.retrieve_memory")
    if specialist_source == "owners":
        capabilities_used.append("specialist_resolution.resolve_specialist_disciplines")
    if astra_goal_source == "owners":
        capabilities_used.append("astra_goal_context.load_astra_goal_context")

    memory_retrieval = plan.get("memory_retrieval")
    memory_items = (
        _as_list(memory_retrieval.get("items"))
        if isinstance(memory_retrieval, Mapping)
        else []
    )
    memory_row = _stage(
        "memory_retrieval",
        "COMPLETED" if isinstance(memory_retrieval, Mapping) else "NOT_SUPPLIED",
        item_count=len(memory_items),
        rejected_count=(
            int(memory_retrieval.get("rejected_count", 0) or 0)
            if isinstance(memory_retrieval, Mapping)
            else 0
        ),
        tenant_id=memory_tenant_id,
    )
    stages.append(memory_row)
    option_row = _stage(
        "option_deliberation",
        "COMPLETED",
        option_count=len(plan.get("options", [])),
        plan_state=plan.get("plan_state"),
    )
    stages.append(option_row)
    astra_trace = plan.get("astra_goal_context_trace")
    planning_stage = _stage(
        "planning",
        plan.get("plan_state", "UNKNOWN"),
        plan_ref=plan.get("plan_ref"),
        plan_digest=plan.get("plan_digest"),
        selected_option_id=plan.get("selected_option_id"),
        astra_goal_context_status=(
            astra_trace.get("status")
            if isinstance(astra_trace, Mapping)
            else None
        ),
        astra_primary_goal_key=(
            astra_trace.get("primary_goal_key")
            if isinstance(astra_trace, Mapping)
            else None
        ),
        revision_round=0,
    )
    stages.append(planning_stage)

    if inference_enabled:
        if plan.get("selected_plan") is None:
            for name in (
                "comparative_evaluation",
                "adversarial_critique",
                "planning_revision",
            ):
                token = _begin_stage(name)
                row = _stage(name, "NOT_PERFORMED", reason="no_selected_plan")
                stages.append(row)
                _accept_stage(token, row)
        else:
            comparative_token = _begin_stage("comparative_evaluation")
            comparative_evaluation = _run_leased_stage(
                (
                    memory_token,
                    option_token,
                    planning_token,
                    comparative_token,
                ),
                evaluate_options,
                inference_service,
                task_packet=packet,
                plan=plan,
                context=intelligence_context,
                world_state=world,
                memory_retrieval=memory_retrieval,
            )
            capabilities_used.append("cognitive_deliberation.evaluate_options")
            if note_inference("comparative_evaluation", comparative_evaluation):
                inference_attempted = True
            comparative_status = str(
                comparative_evaluation.get("status") or "UNKNOWN"
            )
            comparative_row = _stage(
                "comparative_evaluation",
                (
                    "COMPLETED"
                    if comparative_status == "COMPLETED"
                    else f"DEGRADED:{comparative_status}"
                ),
                evaluation_count=len(
                    comparative_evaluation.get("evaluations") or []
                ),
                preferred_option_id=comparative_evaluation.get(
                    "preferred_option_id"
                ),
                advisory_only=True,
                failure_class=comparative_evaluation.get("failure_class"),
            )
            stages.append(comparative_row)
            _accept_stage(comparative_token, comparative_row)

            reserved_ids = {
                str(option.get("option_id"))
                for option in plan.get("options") or []
                if isinstance(option, Mapping)
                and option.get("option_id") is not None
            }
            adversarial_token = _begin_stage("adversarial_critique")
            adversarial_critique = _run_leased_stage(
                (
                    memory_token,
                    option_token,
                    planning_token,
                    adversarial_token,
                ),
                critique_and_revise,
                inference_service,
                task_packet=packet,
                plan=plan,
                comparative=comparative_evaluation,
                context=intelligence_context,
                reserved_option_ids=reserved_ids,
                world_state=world,
            )
            capabilities_used.append("cognitive_deliberation.critique_and_revise")
            if note_inference("adversarial_critique", adversarial_critique):
                inference_attempted = True
            critique_status = str(adversarial_critique.get("status") or "UNKNOWN")
            adversarial_row = _stage(
                "adversarial_critique",
                (
                    "COMPLETED"
                    if critique_status == "COMPLETED"
                    else f"DEGRADED:{critique_status}"
                ),
                verdict=adversarial_critique.get("verdict"),
                revision_status=adversarial_critique.get("revision_status"),
                failure_class=adversarial_critique.get("failure_class"),
                advisory_only=True,
            )
            stages.append(adversarial_row)
            _accept_stage(adversarial_token, adversarial_row)

            planning_revision_token = _begin_stage("planning_revision")
            revision_status = "NO_REVISION_PROPOSED"
            revision_reason = None
            revised_option = adversarial_critique.get("revised_option")
            if adversarial_critique.get("revision_status") == "REJECTED":
                revision_status = "REVISION_REJECTED"
                revision_reason = adversarial_critique.get("revision_reason")
            elif (
                critique_status == "COMPLETED"
                and adversarial_critique.get("verdict") == "REVISE"
                and isinstance(revised_option, Mapping)
            ):
                base_plan_digest = plan.get("plan_digest")
                base_selected = plan.get("selected_option_id")
                try:
                    candidate_plan = _run_leased_stage(
                        (
                            memory_token,
                            option_token,
                            planning_token,
                            planning_revision_token,
                        ),
                        build_deliberative_plan,
                        packet,
                        [*option_rows, revised_option],
                        world_state=world,
                        available_specialists=specialits,
                        granted_capabilities=grants,
                        authority_mode=authority_mode,
                        approval_present=approval_present,
                        agent_id=agent_id,
                        evaluated_at=timestamp,
                        specialist_source=specialist_source,
                        memory_source=memory_source,
                        memory_tenant_id=memory_tenant_id,
                        memory_retrieved_at=timestamp,
                        astra_goal_source=astra_goal_source,
                    )
                except ValueError as exc:
                    candidate_plan = None
                    revision_status = "REVISION_REJECTED"
                    revision_reason = f"planner_validation_failed:{exc}"
                else:
                    if (
                        candidate_plan.get("selected_option_id")
                        == revised_option.get("option_id")
                    ):
                        revision_status = "REVISION_APPLIED"
                        plan = candidate_plan
                        revised_digest = plan.get("plan_digest")
                        planning_stage.update({
                            "status": plan.get("plan_state", "UNKNOWN"),
                            "plan_ref": plan.get("plan_ref"),
                            "plan_digest": plan.get("plan_digest"),
                            "selected_option_id": plan.get("selected_option_id"),
                            "revision_round": 1,
                        })
                        memory_retrieval = plan.get("memory_retrieval")
                        for row in stages:
                            if (
                                row.get("stage") == "memory_retrieval"
                                and isinstance(memory_retrieval, Mapping)
                            ):
                                row["item_count"] = len(
                                    _as_list(memory_retrieval.get("items"))
                                )
                                row["rejected_count"] = int(
                                    memory_retrieval.get("rejected_count", 0) or 0
                                )
                    else:
                        revision_status = "REVISION_NOT_SELECTED"
                        revised_digest = candidate_plan.get("plan_digest")
                plan_revision = {
                    "schema_version": "athena.plan_revision.v1",
                    "round": 1,
                    "base_plan_digest": base_plan_digest,
                    "base_selected_option_id": base_selected,
                    "revised_option_id": (
                        revised_option.get("option_id")
                        if isinstance(revised_option, Mapping)
                        else None
                    ),
                    "revised_plan_digest": (
                        revised_digest
                        if revision_status in {
                            "REVISION_APPLIED", "REVISION_NOT_SELECTED"
                        }
                        else None
                    ),
                    "revised_selected_option_id": (
                        plan.get("selected_option_id")
                        if revision_status == "REVISION_APPLIED"
                        else None
                    ),
                    "applied": revision_status == "REVISION_APPLIED",
                    "status": revision_status,
                    "revision_reason": revision_reason,
                    "planner_validated": revision_status in {
                        "REVISION_APPLIED", "REVISION_NOT_SELECTED"
                    },
                    "execution_authority": "none",
                }
            if plan_revision is None and revision_status == "REVISION_REJECTED":
                plan_revision = {
                    "schema_version": "athena.plan_revision.v1",
                    "round": 1,
                    "base_plan_digest": plan.get("plan_digest"),
                    "base_selected_option_id": plan.get("selected_option_id"),
                    "revised_option_id": adversarial_critique.get(
                        "rejected_revised_option_id"
                    ),
                    "revised_plan_digest": None,
                    "revised_selected_option_id": None,
                    "applied": False,
                    "status": "REVISION_REJECTED",
                    "revision_reason": revision_reason,
                    "planner_validated": False,
                    "execution_authority": "none",
                }
            revision_stage_status = revision_status
            if (
                critique_status != "COMPLETED"
                and revision_status == "NO_REVISION_PROPOSED"
            ):
                revision_stage_status = "SKIPPED_CRITIQUE_NOT_COMPLETED"
            planning_revision_row = _stage(
                "planning_revision",
                revision_stage_status,
                applied=bool(plan_revision and plan_revision.get("applied")),
                base_plan_digest=(
                    None
                    if plan_revision is None
                    else plan_revision.get("base_plan_digest")
                ),
                revised_plan_digest=(
                    None
                    if plan_revision is None
                    else plan_revision.get("revised_plan_digest")
                ),
                execution_authority="none",
            )
            stages.append(planning_revision_row)
            _accept_stage(planning_revision_token, planning_revision_row)
        _accept_stage(memory_token, memory_row)
        _accept_stage(option_token, option_row)
        _accept_stage(planning_token, planning_stage)
    else:
        _accept_stage(memory_token, memory_row)
        _accept_stage(option_token, option_row)
        _accept_stage(planning_token, planning_stage)
        for name in (
            "comparative_evaluation",
            "adversarial_critique",
            "planning_revision",
        ):
            token = _begin_stage(name)
            row = _stage(
                name, "NOT_PERFORMED", reason="inference_service_not_supplied"
            )
            stages.append(row)
            _accept_stage(token, row)

    allocation_token = _begin_stage("specialist_allocation")
    allocation = _specialist_allocation(plan)
    allocation_row = _stage(
        "specialist_allocation",
        allocation["status"],
        assignment_count=allocation["assignment_count"],
        wave_count=allocation["wave_count"],
        unresolved_specialist_count=allocation["unresolved_specialist_count"],
    )
    stages.append(allocation_row)
    _accept_stage(allocation_token, allocation_row)

    meta_token = _begin_stage("metacognitive_review")
    iv_token = _begin_stage("independent_verification")
    decision_token = _begin_stage("decision")
    approval_token = _begin_stage("approval_gate")
    owner_collection: dict[str, Any] | None = None
    if verification_evidence_source == "owners":
        owner_collection = _run_leased_stage(
            (meta_token, iv_token, decision_token, approval_token),
            collect_owner_verification_evidence,
            plan,
            completion_snapshot=completion_snapshot,
            evaluated_at=timestamp,
            tenant_id=tenant_value,
        )
        decision = _run_leased_stage(
            (meta_token, iv_token, decision_token, approval_token),
            evaluate_plan_decision,
            plan,
            verification_evidence_source="owners",
            owner_verification_evidence=owner_collection,
            evaluated_at=timestamp,
        )
        capabilities_used.extend([
            "cognitive_decision.collect_owner_verification_evidence",
            "cognitive_decision.evaluate_plan_decision",
        ])
    else:
        decision = _run_leased_stage(
            (meta_token, iv_token, decision_token, approval_token),
            evaluate_plan_decision,
            plan,
            verification_evidence=evidence_rows,
            verification_evidence_source="caller_supplied",
            evaluated_at=timestamp,
        )
        capabilities_used.append("cognitive_decision.evaluate_plan_decision")

    meta = decision.get("metacognitive_review")
    meta_state = meta.get("review_state") if isinstance(meta, Mapping) else "UNKNOWN"
    meta_row = _stage("metacognitive_review", str(meta_state))
    stages.append(meta_row)
    _accept_stage(meta_token, meta_row)
    independent = decision.get("independent_verification")
    iv_status = (
        independent.get("status") if isinstance(independent, Mapping) else "UNKNOWN"
    )
    iv_row = _stage("independent_verification", str(iv_status))
    stages.append(iv_row)
    _accept_stage(iv_token, iv_row)
    decision_state = str(decision.get("decision_state", "UNKNOWN"))
    decision_row = _stage("decision", decision_state)
    stages.append(decision_row)
    _accept_stage(decision_token, decision_row)
    approval = decision.get("approval_gate")
    approval_state = (
        approval.get("state") if isinstance(approval, Mapping) else "UNKNOWN"
    )
    approval_row = _stage("approval_gate", str(approval_state))
    stages.append(approval_row)
    _accept_stage(approval_token, approval_row)
    experience_token = _begin_stage("experience_record")
    experience_row = _stage(
        "experience_record",
        "NOT_RECORDED",
        reason="verified_outcome_owner_not_connected",
    )
    stages.append(experience_row)
    _accept_stage(experience_token, experience_row)

    next_required_inputs: list[dict[str, Any]] = []
    if decision_state == "RETURN_FOR_CORRECTION":
        run_status = "RETURN_FOR_CORRECTION"
    elif decision_state == "INDEPENDENT_EVIDENCE_RECORDED_PENDING_APPROVAL":
        run_status = "PENDING_APPROVAL_REVIEW"
    else:
        run_status = "AWAITING_INDEPENDENT_VERIFICATION"

    if plan.get("plan_state") == "HELD":
        next_required_inputs.append({
            "input": "revised_options",
            "reason": "no_eligible_plan_option",
            "blockers": sorted({
                str(item) for item in _as_list(plan.get("blockers"))
            })[:8],
        })
    elif run_status == "RETURN_FOR_CORRECTION":
        next_required_inputs.append({
            "input": "revised_plan_or_verified_evidence",
            "reason": "decision_returned_for_correction",
            "blockers": sorted({
                str(item) for item in _as_list(decision.get("blockers"))
            })[:8],
        })
    if run_status == "AWAITING_INDEPENDENT_VERIFICATION":
        targets = _as_list(independent.get("targets")) if isinstance(independent, Mapping) else []
        target_ids = sorted({
            str(target.get("target_id"))
            for target in targets
            if isinstance(target, Mapping) and target.get("target_id") is not None
        })
        if iv_status == "NO_BOUND_TARGET":
            next_required_inputs.append({
                "input": "bound_verification_target",
                "reason": "selected_plan_has_no_bound_verification_target",
            })
        elif verification_evidence_source == "caller_supplied":
            next_required_inputs.append({
                "input": "verification_evidence",
                "reason": "bound_verification_targets_await_evidence",
                "target_ids": target_ids,
            })
        else:
            next_required_inputs.append({
                "input": "fresh_verified_owner_evidence",
                "reason": "awaiting_evidence_after_owner_collection",
                "target_ids": target_ids,
            })

    attention = []
    if world is not None:
        conflicts = len(_as_list(world.get("conflicts")))
        if conflicts:
            attention.append({
                "priority": 85,
                "code": "world_state_conflicts_unresolved",
                "stage": "world_state_projection",
                "detail": conflicts,
            })
        if world.get("state") == "UNKNOWN":
            attention.append({
                "priority": 70,
                "code": "world_state_unknown",
                "stage": "world_state_projection",
                "detail": "no_supported_world_observations",
            })
    elif plan.get("plan_state") == "HELD":
        attention.append({
            "priority": 40,
            "code": "world_state_not_supplied",
            "stage": "world_state_projection",
            "detail": "world_state_not_supplied",
        })
    if astra_goal_source == "owners" and isinstance(astra_trace, Mapping):
        if astra_trace.get("status") != "AVAILABLE":
            attention.append({
                "priority": 88,
                "code": "astra_goal_context_unavailable",
                "stage": "planning",
                "detail": str(
                    astra_trace.get("failure_reason")
                    or astra_trace.get("status")
                )[:300],
                "requires": "valid_astra_executive_snapshot",
            })
        elif plan.get("plan_state") == "HELD" and any(
            str(blocker).startswith("astra_primary_goal_not_supported:")
            for blocker in _as_list(plan.get("blockers"))
        ):
            attention.append({
                "priority": 78,
                "code": "astra_primary_goal_not_aligned",
                "stage": "planning",
                "detail": str(
                    astra_trace.get("primary_goal_key") or ""
                )[:128],
                "requires": "option_supports_primary_astra_goal",
            })
    if plan.get("plan_state") == "HELD":
        attention.append({
            "priority": 90,
            "code": "plan_held_no_eligible_option",
            "stage": "planning",
            "detail": "no_eligible_plan_option",
            "requires": "revised_options",
        })
        for blocker in sorted({str(b) for b in _as_list(plan.get("blockers"))})[:5]:
            attention.append({
                "priority": 75,
                "code": "plan_blocker",
                "stage": "planning",
                "detail": blocker[:300],
            })
    for discipline in sorted({
        str(row.get("specialist_discipline"))
        for row in allocation["assignments"]
        if row["assignment_status"] == "UNRESOLVED_SPECIALIST"
        and row.get("specialist_discipline")
    }):
        attention.append({
            "priority": 80,
            "code": "specialist_unresolved",
            "stage": "specialist_allocation",
            "detail": discipline[:300],
            "requires": "approved_specialist_owner_record_or_discipline_change",
        })
    for discipline in sorted({
        str(row.get("specialist_discipline"))
        for row in allocation["assignments"]
        if row["assignment_status"] in {
            "ASSIGNED_OWNER_RECORD_AGENT_NOT_AUTHENTICATED",
            "ASSIGNED_CALLER_SUPPLIED_NOT_AUTHENTICATED",
        }
        and row.get("specialist_discipline")
    }):
        attention.append({
            "priority": 55,
            "code": "specialist_identity_unauthenticated",
            "stage": "specialist_allocation",
            "detail": discipline[:300],
            "requires": "authenticated_worker_identity_and_authority_grant",
        })
    if isinstance(memory_retrieval, Mapping):
        for owner in _as_list(memory_retrieval.get("owners")):
            if not isinstance(owner, Mapping):
                continue
            if owner.get("status") not in {"AVAILABLE", "RETRIEVED", "OK"}:
                attention.append({
                    "priority": 45,
                    "code": "memory_owner_unavailable",
                    "stage": "memory_retrieval",
                    "detail": f"{owner.get('owner')}:{owner.get('status')}"[:300],
                })
        rejected_count = int(memory_retrieval.get("rejected_count", 0) or 0)
        if rejected_count:
            attention.append({
                "priority": 35,
                "code": "memory_items_rejected",
                "stage": "memory_retrieval",
                "detail": rejected_count,
            })
    verified_targets = (
        _as_list(independent.get("targets"))
        if isinstance(independent, Mapping)
        else []
    )
    failed_target_count = sum(
        1 for target in verified_targets
        if isinstance(target, Mapping) and (
            target.get("status") in {"FAILED", "FAILED_OR_HELD"}
            or (
                isinstance(target.get("evidence"), Mapping)
                and target["evidence"].get("outcome") == "FAILED_OR_HELD"
            )
        )
    )
    if iv_status in {"FAILED", "FAILED_OR_HELD"} or failed_target_count:
        attention.append({
            "priority": 95,
            "code": "independent_verification_failed_or_held",
            "stage": "independent_verification",
            "detail": decision_state,
        })
    elif iv_status == "AWAITING_EVIDENCE":
        attention.append({
            "priority": 85,
            "code": "independent_verification_awaiting_evidence",
            "stage": "independent_verification",
            "detail": "bound_verification_targets_await_evidence",
        })
    elif iv_status == "NO_BOUND_TARGET":
        attention.append({
            "priority": 80,
            "code": "independent_verification_no_bound_target",
            "stage": "independent_verification",
            "detail": "selected_plan_has_no_bound_verification_target",
        })
    if decision_state == "RETURN_FOR_CORRECTION":
        attention.append({
            "priority": 90,
            "code": "decision_return_for_correction",
            "stage": "decision",
            "detail": "independent_verification_failed_or_planned_claims_held",
        })
    if decision_state == "INDEPENDENT_EVIDENCE_RECORDED_PENDING_APPROVAL":
        attention.append({
            "priority": 50,
            "code": "approval_gate_required_not_granted",
            "stage": "approval_gate",
            "detail": "warden_governor_and_founder_approval_not_connected",
            "requires": "warden_governor_or_founder_approval",
        })
    if inference_enabled:
        if (
            strategy_generation is not None
            and strategy_generation.get("status")
            not in {"COMPLETED", "SKIPPED_OPTION_LIMIT"}
        ):
            strategy_failure = str(strategy_generation.get("status") or "UNKNOWN")
            attention.append({
                "priority": 88,
                "code": (
                    "model_inference_unavailable"
                    if strategy_failure == "UNAVAILABLE"
                    else "model_inference_invalid_output"
                ),
                "stage": "strategy_generation",
                "detail": str(
                    strategy_generation.get("failure_class") or strategy_failure
                )[:120],
                "requires": "caller_options_or_repaired_inference",
            })
        if (
            strategy_generation is not None
            and strategy_generation.get("status") == "COMPLETED"
            and int(strategy_generation.get("rejected_option_count") or 0) > 0
        ):
            attention.append({
                "priority": 60,
                "code": "model_generated_options_rejected",
                "stage": "strategy_generation",
                "detail": int(
                    strategy_generation.get("rejected_option_count") or 0
                ),
            })
        if (
            strategy_generation is not None
            and strategy_generation.get("missing_information")
        ):
            attention.append({
                "priority": 65,
                "code": "model_reported_missing_information",
                "stage": "hypothesis_generation",
                "detail": len(strategy_generation.get("missing_information") or []),
            })
        if (
            comparative_evaluation is not None
            and comparative_evaluation.get("status") not in {None, "COMPLETED"}
        ):
            attention.append({
                "priority": 48,
                "code": "comparative_evaluation_degraded",
                "stage": "comparative_evaluation",
                "detail": str(
                    comparative_evaluation.get("failure_class")
                    or comparative_evaluation.get("status")
                )[:120],
            })
        if (
            comparative_evaluation is not None
            and comparative_evaluation.get("status") == "COMPLETED"
            and plan.get("selected_option_id") is not None
            and comparative_evaluation.get("preferred_option_id")
            not in {None, plan.get("selected_option_id")}
        ):
            attention.append({
                "priority": 40,
                "code": "model_evaluation_differs_from_planner_selection",
                "stage": "comparative_evaluation",
                "detail": str(
                    comparative_evaluation.get("preferred_option_id")
                )[:120],
                "note": "advisory_only_planner_selection_unchanged",
            })
        if (
            adversarial_critique is not None
            and adversarial_critique.get("status") not in {None, "COMPLETED"}
        ):
            attention.append({
                "priority": 48,
                "code": "adversarial_critique_degraded",
                "stage": "adversarial_critique",
                "detail": str(
                    adversarial_critique.get("failure_class")
                    or adversarial_critique.get("status")
                )[:120],
            })
        if (
            plan_revision is not None
            and plan_revision.get("status") == "REVISION_REJECTED"
        ):
            attention.append({
                "priority": 50,
                "code": "proposed_revision_rejected_by_planner",
                "stage": "planning_revision",
                "detail": str(plan_revision.get("revision_reason") or "")[:200],
            })
        if (
            plan_revision is not None
            and plan_revision.get("status") == "REVISION_NOT_SELECTED"
        ):
            attention.append({
                "priority": 42,
                "code": "proposed_revision_not_selected_by_planner",
                "stage": "planning_revision",
                "detail": str(
                    plan_revision.get("revised_option_id") or ""
                )[:120],
            })
    attention.sort(key=lambda row: (
        -row["priority"], row["code"], str(row.get("detail", ""))
    ))

    return finish(
        run_status=run_status,
        stages=stages,
        plan=plan,
        decision=decision,
        allocation=allocation,
        owner_collection=owner_collection,
        next_required_inputs=next_required_inputs,
        attention=attention,
    )
