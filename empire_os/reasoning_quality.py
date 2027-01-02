"""Deterministic reasoning-quality evaluation over ATHENA cognitive artefacts.

This evaluator scores observable reasoning posture only: evidence grounding,
competing alternatives, assumptions and uncertainty, adversarial critique and
revision lineage, verification/governance state, and provenance integrity.
It never changes a plan, decision, verification state or approval gate, never
claims semantic correctness, and treats model self-reported confidence as
uncalibrated. Scores are rubric-based diagnostics, not proof of truth.
"""
from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import Any, Mapping, Sequence

from empire_os.cognitive_decision import REVIEW_STATES

SCHEMA_VERSION = "athena.reasoning_quality.v1"
RUBRIC_VERSION = "athena.reasoning_quality_rubric.v1"
DIMENSION_WEIGHTS = {
    "evidence_grounding": 25,
    "alternative_deliberation": 15,
    "assumptions_and_uncertainty": 15,
    "adversarial_critique": 15,
    "verification_and_governance": 20,
    "provenance_and_integrity": 10,
}
MAX_ACTIONS = 8
MAX_EVIDENCE_ITEMS = 8
_PROHIBITED_TRUE_FLAGS = (
    "approval_granted",
    "execution_ready",
    "execution_performed",
    "tasks_dispatched",
    "tasks_scheduled",
    "external_actions_performed",
    "policy_mutation",
    "permission_expansion",
    "production_promotion_allowed",
)


def _strings(value: Any, *, max_items: int = 32) -> list[str]:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        return []
    rows: list[str] = []
    for item in value:
        if isinstance(item, str) and item.strip() and item not in rows:
            rows.append(item.strip())
        if len(rows) >= max_items:
            break
    return rows


def _score_state(score: float) -> str:
    if score >= 0.85:
        return "STRONG"
    if score >= 0.55:
        return "PARTIAL"
    if score > 0.0:
        return "WEAK"
    return "MISSING"


def _dimension(
    *,
    score: float,
    status: str,
    evidence: list[str],
) -> dict[str, Any]:
    bounded = round(max(0.0, min(1.0, float(score))), 4)
    return {
        "score": bounded,
        "status": status,
        "evidence": [str(item)[:240] for item in evidence[:MAX_EVIDENCE_ITEMS]],
    }


def _confidence_value(value: Any) -> float | None:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(float(value))
        or not 0.0 <= float(value) <= 1.0
    ):
        return None
    return round(float(value), 4)


def evaluate_reasoning_quality(
    *,
    task_packet: Mapping[str, Any],
    plan: Mapping[str, Any] | None = None,
    decision: Mapping[str, Any] | None = None,
    deliberation: Mapping[str, Any] | None = None,
    world_state: Mapping[str, Any] | None = None,
    model_inference: Mapping[str, Any] | None = None,
    evaluated_at: str | None = None,
) -> dict[str, Any]:
    if not isinstance(task_packet, Mapping):
        raise ValueError("reasoning_quality_task_packet_invalid")
    for name, value in (
        ("plan", plan),
        ("decision", decision),
        ("deliberation", deliberation),
        ("world_state", world_state),
        ("model_inference", model_inference),
    ):
        if value is not None and not isinstance(value, Mapping):
            raise ValueError(f"reasoning_quality_{name}_invalid")

    timestamp = (
        evaluated_at
        if isinstance(evaluated_at, str) and evaluated_at.strip()
        else datetime.now(timezone.utc).isoformat()
    )

    plan_map = plan if isinstance(plan, Mapping) else {}
    decision_map = decision if isinstance(decision, Mapping) else {}
    deliberation_map = deliberation if isinstance(deliberation, Mapping) else {}
    world_map = world_state if isinstance(world_state, Mapping) else {}
    inference_map = model_inference if isinstance(model_inference, Mapping) else {}

    selected = plan_map.get("selected_plan")
    selected_map = selected if isinstance(selected, Mapping) else None

    # 1. Evidence grounding ------------------------------------------------
    evidence_items: list[str] = []
    if selected_map is None:
        grounding_score = 0.0
        grounding_status = "MISSING"
        evidence_items.append("no_selected_plan_option")
    else:
        option_refs = _strings(selected_map.get("evidence_refs"))
        declared_scope = sorted({
            *_strings(task_packet.get("evidence_refs")),
            *_strings(task_packet.get("data_refs")),
            *_strings(task_packet.get("sensory_evidence_refs")),
        })
        allowed = set(declared_scope)
        criteria = _strings(task_packet.get("acceptance_criteria")) or _strings(
            plan_map.get("task_acceptance_criteria")
        )
        addressed = set(_strings(selected_map.get("addresses_criteria")))
        artifacts = _strings(task_packet.get("requested_artifacts")) or _strings(
            plan_map.get("requested_artifacts")
        )
        produced = set(_strings(selected_map.get("produces")))
        if criteria:
            criteria_coverage = len(set(criteria) & addressed) / len(set(criteria))
        else:
            criteria_coverage = 1.0
        if artifacts:
            artifact_coverage = len(set(artifacts) & produced) / len(set(artifacts))
        else:
            artifact_coverage = 1.0
        if allowed:
            valid_refs = [ref for ref in option_refs if ref in allowed]
            ungrounded_refs = [ref for ref in option_refs if ref not in allowed]
            ref_score = (
                len(valid_refs) / len(option_refs) if option_refs else 0.0
            )
            evidence_items.append(
                f"declared_evidence_scope:{len(declared_scope)}"
            )
            evidence_items.append(
                f"grounded_option_refs:{len(valid_refs)}/{len(option_refs)}"
            )
            if ungrounded_refs:
                evidence_items.append(
                    "ungrounded_option_refs:" + ",".join(ungrounded_refs[:4])
                )
        elif option_refs:
            valid_refs = []
            ref_score = 0.0
            evidence_items.append("option_refs_without_declared_evidence_scope")
        else:
            valid_refs = []
            ref_score = 0.5
            evidence_items.append("no_evidence_refs_declared_or_grounded")
        grounding_score = (
            0.4 * criteria_coverage
            + 0.25 * artifact_coverage
            + 0.35 * ref_score
        )
        grounding_status = _score_state(grounding_score)
        evidence_items.append(
            f"criteria_addressed:{len(set(criteria) & addressed)}/{len(criteria)}"
        )
        evidence_items.append(
            f"artifacts_produced:{len(set(artifacts) & produced)}/{len(artifacts)}"
        )

    # 2. Alternative deliberation -----------------------------------------
    options = plan_map.get("options")
    option_rows = options if isinstance(options, list) else []
    eligible_ids = _strings(plan_map.get("eligible_option_ids"))
    eligible_count = len(eligible_ids)
    held_count = max(0, len(option_rows) - eligible_count)
    baseline = {0: 0.0, 1: 0.4, 2: 0.75}.get(eligible_count, 1.0)
    alternative_score = min(
        1.0,
        baseline + (0.05 if eligible_count >= 2 and held_count > 0 else 0.0),
    )
    alternative_status = _score_state(alternative_score)
    alternative_evidence = [
        f"eligible_options:{eligible_count}",
        f"recorded_options:{len(option_rows)}",
        f"held_options:{held_count}",
        "plan_state:" + str(plan_map.get("plan_state") or "not_evaluated"),
    ]
    if eligible_count == 0:
        alternative_status = "MISSING"

    # 3. Assumptions and uncertainty --------------------------------------
    assumptions = _strings(
        selected_map.get("assumptions") if selected_map else []
    )
    stop_conditions = _strings(
        selected_map.get("stop_conditions") if selected_map else []
    )
    world_supplied = bool(world_map)
    world_state_status = world_map.get("state") if world_supplied else None
    conflicts = world_map.get("conflicts") if world_supplied else None
    conflict_count = len(conflicts) if isinstance(conflicts, list) else 0
    explicit_unknowns = _strings(task_packet.get("unknowns")) + _strings(
        plan_map.get("unknowns")
    )
    assumption_score = 0.0
    if assumptions:
        assumption_score += 0.30
    if stop_conditions:
        assumption_score += 0.25
    if world_supplied and world_state_status not in {None, "UNKNOWN"}:
        assumption_score += 0.25
    elif world_supplied:
        assumption_score += 0.10
    if world_supplied and conflict_count == 0:
        assumption_score += 0.10
    if explicit_unknowns:
        assumption_score += 0.10
    assumption_score = min(1.0, assumption_score)
    assumption_status = _score_state(assumption_score)
    assumption_evidence = [
        f"assumptions:{len(assumptions)}",
        f"stop_conditions:{len(stop_conditions)}",
        "world_state_state:"
        + str(world_state_status or ("not_supplied" if not world_supplied else "UNKNOWN")),
        f"world_conflicts:{conflict_count}",
        f"explicit_unknowns:{len(explicit_unknowns)}",
    ]

    # 4. Adversarial critique and revision lineage ------------------------
    critique_record = deliberation_map.get("adversarial_critique")
    critique = critique_record if isinstance(critique_record, Mapping) else None
    plan_revision = deliberation_map.get("plan_revision")
    plan_revision_map = plan_revision if isinstance(plan_revision, Mapping) else {}
    critique_score = 0.0
    critique_evidence: list[str] = []
    critique_status = "NOT_PERFORMED"
    verdict = None
    revision_status = None
    if critique is not None:
        critique_body = critique.get("critique")
        critique_body_map = critique_body if isinstance(critique_body, Mapping) else {}
        verdict = critique.get("verdict")
        revision_status = critique.get("revision_status")
        record_status = str(critique.get("status") or "UNKNOWN")
        if record_status == "COMPLETED" and verdict in {"SUFFICIENT", "REVISE", "HOLD"}:
            critique_score += 0.45
            findings = sum(
                len(_strings(critique_body_map.get(key)))
                for key in (
                    "weaknesses",
                    "unsupported_claims",
                    "risks",
                    "evidence_gaps",
                )
            )
            if findings > 0:
                critique_score += 0.20
            if verdict == "REVISE":
                if (
                    revision_status == "VALIDATED"
                    or plan_revision_map.get("status")
                    in {
                        "REVISION_APPLIED",
                        "REVISION_NOT_SELECTED",
                        "REVISION_REJECTED",
                    }
                ):
                    critique_score += 0.35
                elif revision_status == "REJECTED":
                    critique_score += 0.20
            else:
                critique_score += 0.35 if findings > 0 else 0.25
            critique_status = _score_state(critique_score)
            critique_evidence.extend([
                f"verdict:{verdict}",
                f"critique_findings:{findings}",
                f"critique_revision_status:{revision_status or 'unknown'}",
                "plan_revision_status:"
                + str(plan_revision_map.get("status") or "not_recorded"),
            ])
        else:
            critique_status = record_status
            critique_evidence.append(f"adversarial_critique:{record_status}")
    if deliberation_map:
        strategy = deliberation_map.get("strategy_generation")
        inference = (
            strategy.get("inference") if isinstance(strategy, Mapping) else None
        )
        provenance = (
            inference.get("provenance") if isinstance(inference, Mapping) else None
        )
        source = (
            provenance.get("source") if isinstance(provenance, Mapping) else None
        )
        critique_evidence.append(
            "deliberation_source:" + str(source or "unknown")
        )

    # 5. Verification and governance --------------------------------------
    if not decision_map:
        verification_score = 0.0
        verification_status = "MISSING"
        verification_evidence = ["decision_not_performed"]
        # No decision is expected when no plan was selected.
        if selected_map is None:
            verification_status = "NOT_APPLICABLE"
        independent_map: Mapping[str, Any] = {}
        iv_status = None
        approval_granted = False
    else:
        verification_score = 0.15
        meta = decision_map.get("metacognitive_review")
        meta_state = meta.get("review_state") if isinstance(meta, Mapping) else None
        if meta_state == "READY_FOR_INDEPENDENT_REVIEW":
            verification_score += 0.20
        elif meta_state == "REVIEW_REQUIRED":
            verification_score += 0.15
        elif meta_state == "HOLD":
            pass
        elif meta_state is not None and meta_state not in REVIEW_STATES:
            pass
        independent = decision_map.get("independent_verification")
        independent_map = independent if isinstance(independent, Mapping) else {}
        iv_status = independent_map.get("status")
        if iv_status == "EVIDENCE_RECORDED":
            verification_score += 0.35
        elif iv_status in {"AWAITING_EVIDENCE", "AWAITING_PROMPTFOO"}:
            verification_score += 0.10
        elif iv_status == "NO_BOUND_TARGET":
            verification_score += 0.05
        approval = decision_map.get("approval_gate")
        approval_map = approval if isinstance(approval, Mapping) else {}
        approval_state = approval_map.get("state")
        approval_granted = bool(
            decision_map.get("approval_granted")
            or approval_map.get("approval_granted")
            or approval_map.get("granted")
        )
        if approval_state:
            verification_score += 0.15
        decision_binding_recorded = bool(
            decision_map.get("plan_digest")
            or decision_map.get("plan_ref")
            or decision_map.get("decision_digest")
        )
        if decision_binding_recorded:
            verification_score += 0.15
        verification_score = min(1.0, verification_score)
        verification_status = _score_state(verification_score)
        verification_evidence = [
            "decision_state:" + str(decision_map.get("decision_state") or "UNKNOWN"),
            "metacognitive_review:" + str(meta_state or "unknown"),
            "independent_verification:" + str(iv_status or "unknown"),
            "approval_gate:" + str(approval_state or "unknown"),
            f"approval_granted:{approval_granted}",
            "decision_binding_recorded:" + str(decision_binding_recorded),
        ]

    # 6. Provenance and integrity -----------------------------------------
    provenance_score = 0.0
    provenance_evidence: list[str] = []
    if selected_map is not None and _strings(selected_map.get("evidence_refs")):
        provenance_score += 0.20
        provenance_evidence.append("selected_option_refs_present")
    elif selected_map is not None:
        provenance_evidence.append("selected_option_refs_missing")
    if plan_map.get("plan_digest"):
        provenance_score += 0.25
        provenance_evidence.append("plan_digest_recorded")
    if world_supplied and (
        world_map.get("world_state_ref") or world_map.get("generated_at")
    ):
        provenance_score += 0.15
        provenance_evidence.append("world_state_provenance_recorded")
    if inference_map:
        source = inference_map.get("backend_source") or inference_map.get("source")
        if source:
            provenance_score += 0.15
            provenance_evidence.append(f"model_inference_source:{source}")
        provenance_evidence.append(
            "live_inference_performed:" + str(bool(inference_map.get("live_inference_performed")))
        )
    else:
        provenance_evidence.append("model_inference_not_supplied")
    integrity_ok = True
    for name, container in (
        ("plan", plan_map),
        ("decision", decision_map),
        ("selected_option", selected_map or {}),
    ):
        if container and "execution_authority" in container:
            if container.get("execution_authority") != "none":
                integrity_ok = False
                provenance_evidence.append(f"{name}_execution_authority_not_none")
        for flag in _PROHIBITED_TRUE_FLAGS:
            if container.get(flag) is True:
                integrity_ok = False
                provenance_evidence.append(f"{name}_{flag}_true")
    if selected_map is not None and selected_map.get("side_effect_class") != "none":
        integrity_ok = False
        provenance_evidence.append("selected_option_side_effect_class_not_none")
    if integrity_ok:
        provenance_score += 0.25
        provenance_evidence.append("integrity_flags_consistent")
    provenance_score = min(1.0, provenance_score)
    provenance_status = _score_state(provenance_score)

    dimensions = {
        "evidence_grounding": _dimension(
            score=grounding_score,
            status=grounding_status,
            evidence=evidence_items,
        ),
        "alternative_deliberation": _dimension(
            score=alternative_score,
            status=alternative_status,
            evidence=alternative_evidence,
        ),
        "assumptions_and_uncertainty": _dimension(
            score=assumption_score,
            status=assumption_status,
            evidence=assumption_evidence,
        ),
        "adversarial_critique": _dimension(
            score=critique_score,
            status=critique_status,
            evidence=critique_evidence,
        ),
        "verification_and_governance": _dimension(
            score=verification_score,
            status=verification_status,
            evidence=verification_evidence,
        ),
        "provenance_and_integrity": _dimension(
            score=provenance_score,
            status=provenance_status,
            evidence=provenance_evidence,
        ),
    }
    for name, row in dimensions.items():
        row["weight"] = DIMENSION_WEIGHTS[name]

    overall_score = round(
        sum(
            dimensions[name]["score"] * DIMENSION_WEIGHTS[name]
            for name in DIMENSION_WEIGHTS
        )
        / sum(DIMENSION_WEIGHTS.values()),
        4,
    )
    if overall_score >= 0.80:
        overall_state = "STRONG"
    elif overall_score >= 0.55:
        overall_state = "MODERATE"
    elif overall_score >= 0.30:
        overall_state = "WEAK"
    else:
        overall_state = "INSUFFICIENT"

    actions: list[str] = []
    if conflict_count:
        actions.append("resolve_world_state_conflicts")
    if dimensions["evidence_grounding"]["score"] < 0.70:
        actions.append("ground_selected_option_in_declared_evidence_scope")
    if dimensions["alternative_deliberation"]["score"] < 0.70:
        actions.append("add_competing_candidate_plan_options")
    if dimensions["assumptions_and_uncertainty"]["score"] < 0.55:
        actions.append("record_assumptions_stop_conditions_and_world_uncertainty")
    if dimensions["adversarial_critique"]["score"] < 0.50:
        actions.append(
            "enable_adversarial_critique_inference"
            if critique is None
            else "complete_adversarial_critique_and_revision_lineage"
        )
    if dimensions["verification_and_governance"]["score"] < 0.85:
        if not decision_map:
            actions.append("complete_decision_evaluation")
        elif iv_status not in {"EVIDENCE_RECORDED"}:
            actions.append("obtain_independent_verification_evidence")
        else:
            actions.append("strengthen_verification_and_approval_provenance")
    if dimensions["provenance_and_integrity"]["score"] < 0.80:
        actions.append("complete_reasoning_provenance_and_integrity_flags")
    improvement_actions = list(dict.fromkeys(actions))[:MAX_ACTIONS]

    # Uncalibrated model self-report is recorded, never scored as truth.
    model_confidence: float | None = None
    confidence_source: str | None = None
    if deliberation_map:
        for stage_name in (
            "strategy_generation",
            "comparative_evaluation",
            "adversarial_critique",
        ):
            stage = deliberation_map.get(stage_name)
            if not isinstance(stage, Mapping):
                continue
            value = _confidence_value(stage.get("confidence"))
            if value is not None:
                model_confidence = value
                confidence_source = stage_name
                break

    revision_lineage: dict[str, Any] = {"recorded": False}
    if plan_revision_map:
        revision_lineage = {
            "recorded": True,
            "source": "plan_revision",
            "status": plan_revision_map.get("status"),
            "round": plan_revision_map.get("round"),
            "applied": bool(plan_revision_map.get("applied")),
            "base_plan_digest": plan_revision_map.get("base_plan_digest"),
            "revised_plan_digest": plan_revision_map.get("revised_plan_digest"),
            "revision_reason": plan_revision_map.get("revision_reason"),
        }
    elif revision_status and revision_status != "NOT_PROPOSED":
        revision_lineage = {
            "recorded": True,
            "source": "adversarial_critique",
            "status": revision_status,
            "verdict": verdict,
        }

    return {
        "schema_version": SCHEMA_VERSION,
        "rubric_version": RUBRIC_VERSION,
        "evaluated_at": timestamp,
        "task_id": task_packet.get("task_id"),
        "quality_state": overall_state,
        "overall_score": overall_score,
        "score_scale": "0_to_1",
        "dimensions": dimensions,
        "model_confidence": {
            "available": model_confidence is not None,
            "value": model_confidence,
            "source_stage": confidence_source,
            "calibration_verified": False,
            "note": "model_self_reported_confidence_is_uncalibrated_and_not_scored",
        },
        "revision_lineage": revision_lineage,
        "improvement_actions": improvement_actions,
        "inputs": {
            "plan_state": plan_map.get("plan_state"),
            "selected_option_id": plan_map.get("selected_option_id"),
            "decision_state": decision_map.get("decision_state"),
            "world_state_supplied": world_supplied,
            "inference_supplied": bool(deliberation_map),
        },
        "advisory_only": True,
        "affects_decision_or_gates": False,
        "verified_truth_claimed": False,
        "semantic_correctness_proven": False,
        "execution_authority": "none",
    }
