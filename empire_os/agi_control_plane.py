"""Empire agentic-intelligence control plane.

This module provides typed, evidence-grounded cognitive packets and readiness
analysis. It does not execute tools, widen authority, persist private
chain-of-thought, or mutate production state.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Mapping, Sequence


LAYERS = (
    "grounding",
    "perception",
    "world_model",
    "memory",
    "goals",
    "planning",
    "model_routing",
    "specialists",
    "deliberation",
    "verification",
    "simulation",
    "policy",
    "execution_bus",
    "runtime_safety",
    "learning",
    "self_improvement",
    "evaluation",
    "agent_identity",
    "audit",
)

MEMORY_TYPES = {
    "working",
    "episodic",
    "semantic",
    "procedural",
    "outcome_conditioned",
}

AUTHORITY_MODES = {
    "OBSERVE",
    "ASSIST",
    "GUARDED_EXECUTE",
}

SIDE_EFFECT_CLASSES = {
    "none",
    "reversible_internal",
    "external_communication",
    "commercial_mutation",
    "financial",
    "infrastructure",
}


def _text(value: Any) -> str:
    return str(value or "").strip()


def _number(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


@dataclass(frozen=True)
class MemoryRef:
    memory_type: str
    ref: str
    observed_at: str | None = None
    verified_outcome: bool | None = None

    def validate(self) -> None:
        if self.memory_type not in MEMORY_TYPES:
            raise ValueError("unsupported memory_type")
        if not _text(self.ref):
            raise ValueError("memory ref required")
        if self.memory_type == "outcome_conditioned" and self.verified_outcome is not True:
            raise ValueError("outcome_conditioned memory requires verified_outcome=true")

    def as_dict(self) -> dict[str, Any]:
        self.validate()
        return asdict(self)


@dataclass(frozen=True)
class CandidateOption:
    option_id: str
    summary: str
    expected_value_cents: float | None
    expected_cost_cents: float | None
    risk_score: float | None
    reversible: bool
    required_authority: str
    evidence_refs: tuple[str, ...]

    def validate(self) -> None:
        if not _text(self.option_id) or not _text(self.summary):
            raise ValueError("option_id and summary required")
        if self.risk_score is not None and not 0 <= self.risk_score <= 1:
            raise ValueError("risk_score must be between 0 and 1")
        if not _text(self.required_authority):
            raise ValueError("required_authority required")
        if not self.evidence_refs:
            raise ValueError("candidate option requires evidence_refs")

    def as_dict(self) -> dict[str, Any]:
        self.validate()
        result = asdict(self)
        result["evidence_refs"] = list(self.evidence_refs)
        if self.expected_value_cents is not None and self.expected_cost_cents is not None:
            result["expected_gross_value_cents"] = (
                self.expected_value_cents - self.expected_cost_cents
            )
        else:
            result["expected_gross_value_cents"] = None
        return result


def build_cognitive_packet(
    *,
    task_id: str,
    goal: str,
    evidence_refs: Sequence[str],
    world_state_ref: str,
    memory_refs: Sequence[Mapping[str, Any]] = (),
    options: Sequence[Mapping[str, Any]] = (),
    selected_option_id: str | None = None,
    constraints: Sequence[str] = (),
    verifier: Mapping[str, Any] | None = None,
    policy: Mapping[str, Any] | None = None,
    authority_mode: str = "OBSERVE",
    side_effect_class: str = "none",
) -> dict[str, Any]:
    """Create an auditable cognitive packet without exposing chain-of-thought."""
    task_id = _text(task_id)
    goal = _text(goal)
    world_state_ref = _text(world_state_ref)
    evidence = tuple(dict.fromkeys(_text(ref) for ref in evidence_refs if _text(ref)))
    if not task_id:
        raise ValueError("task_id required")
    if not goal:
        raise ValueError("goal required")
    if not world_state_ref:
        raise ValueError("world_state_ref required")
    if not evidence:
        raise ValueError("evidence_refs required")
    if authority_mode not in AUTHORITY_MODES:
        raise ValueError("unsupported authority_mode")
    if side_effect_class not in SIDE_EFFECT_CLASSES:
        raise ValueError("unsupported side_effect_class")
    if authority_mode == "OBSERVE" and side_effect_class != "none":
        raise ValueError("OBSERVE cognitive packets cannot request side effects")

    memories = []
    for raw in memory_refs:
        ref = MemoryRef(
            memory_type=_text(raw.get("memory_type")),
            ref=_text(raw.get("ref")),
            observed_at=_text(raw.get("observed_at")) or None,
            verified_outcome=raw.get("verified_outcome"),
        )
        memories.append(ref.as_dict())

    candidate_options = []
    option_ids: set[str] = set()
    for raw in options:
        option = CandidateOption(
            option_id=_text(raw.get("option_id")),
            summary=_text(raw.get("summary")),
            expected_value_cents=_number(raw.get("expected_value_cents")),
            expected_cost_cents=_number(raw.get("expected_cost_cents")),
            risk_score=_number(raw.get("risk_score")),
            reversible=raw.get("reversible") is True,
            required_authority=_text(raw.get("required_authority")) or "none",
            evidence_refs=tuple(
                _text(ref) for ref in raw.get("evidence_refs", ()) if _text(ref)
            ),
        )
        if option.option_id in option_ids:
            raise ValueError("duplicate option_id")
        option_ids.add(option.option_id)
        candidate_options.append(option.as_dict())

    selected = _text(selected_option_id) or None
    if selected is not None and selected not in option_ids:
        raise ValueError("selected_option_id must reference a candidate option")

    verifier_data = dict(verifier or {})
    verifier_state = {
        "status": _text(verifier_data.get("status")) or "not_run",
        "evidence_supported": verifier_data.get("evidence_supported"),
        "policy_consistent": verifier_data.get("policy_consistent"),
        "freshness_verified": verifier_data.get("freshness_verified"),
        "independent": verifier_data.get("independent"),
        "issues": list(verifier_data.get("issues") or []),
    }
    policy_data = dict(policy or {})
    policy_state = {
        "status": _text(policy_data.get("status")) or "not_checked",
        "capability": _text(policy_data.get("capability")) or None,
        "approval_required": policy_data.get("approval_required"),
        "approval_present": policy_data.get("approval_present"),
        "allowed": policy_data.get("allowed"),
        "blockers": list(policy_data.get("blockers") or []),
    }

    execution_ready = (
        selected is not None
        and verifier_state["status"] == "passed"
        and verifier_state["evidence_supported"] is True
        and verifier_state["policy_consistent"] is True
        and verifier_state["freshness_verified"] is True
        and policy_state["status"] == "passed"
        and policy_state["allowed"] is True
        and (
            policy_state["approval_required"] is not True
            or policy_state["approval_present"] is True
        )
        and authority_mode == "GUARDED_EXECUTE"
        and side_effect_class != "none"
    )

    return {
        "schema_version": "empire_cognitive_packet.v1",
        "task_id": task_id,
        "goal": goal,
        "world_state_ref": world_state_ref,
        "evidence_refs": list(evidence),
        "memory_refs": memories,
        "constraints": list(dict.fromkeys(_text(c) for c in constraints if _text(c))),
        "candidate_options": candidate_options,
        "selected_option_id": selected,
        "verifier": verifier_state,
        "policy": policy_state,
        "authority_mode": authority_mode,
        "side_effect_class": side_effect_class,
        "execution_ready": execution_ready,
        "execution_performed": False,
        "private_chain_of_thought_persisted": False,
        "audit_summary_only": True,
    }


def assess_agi_layer_readiness(
    evidence: Mapping[str, Any],
) -> dict[str, Any]:
    """Assess whether each cognitive layer has explicit evidence-backed support."""
    evidence = dict(evidence or {})

    requirements = {
        "grounding": ("canonical_evidence", "source_provenance", "freshness"),
        "perception": ("bounded_context", "missing_evidence_detection"),
        "world_model": ("temporal_entities", "relationship_graph", "uncertainty"),
        "memory": ("working_memory", "episodic_memory", "semantic_memory", "procedural_memory"),
        "goals": ("explicit_goal", "hard_constraints", "utility_function"),
        "planning": ("multi_option_plan", "dependencies", "economics", "reversibility"),
        "model_routing": ("task_classification", "cost_awareness", "privacy_awareness"),
        "specialists": ("scoped_capabilities", "structured_outputs"),
        "deliberation": ("independent_proposals", "disagreement_capture"),
        "verification": ("independent_verifier", "evidence_check", "policy_check"),
        "simulation": ("simulation_label", "counterfactuals"),
        "policy": ("external_policy_engine", "capability_grants", "approval_checks"),
        "execution_bus": ("typed_tools", "idempotency", "audit_log"),
        "runtime_safety": ("health_observer", "pause_or_quarantine"),
        "learning": ("verified_outcomes", "calibration", "promotion_gate"),
        "self_improvement": ("proposal_only_improvement", "evaluation_before_promotion"),
        "evaluation": ("regression_eval", "shadow_eval", "adversarial_eval"),
        "agent_identity": ("agent_identities", "capability_scope", "versioning"),
        "audit": ("decision_ledger", "evidence_lineage", "outcome_links"),
    }

    layers = []
    for layer in LAYERS:
        required = requirements[layer]
        missing = [key for key in required if evidence.get(key) is not True]
        layers.append({
            "layer": layer,
            "status": "READY" if not missing else "INCOMPLETE",
            "missing": missing,
        })

    ready_count = sum(1 for layer in layers if layer["status"] == "READY")
    blockers = [layer["layer"] for layer in layers if layer["status"] != "READY"]

    return {
        "schema_version": "agi_layer_readiness.v1",
        "claim": "agentic_intelligence_architecture_not_proven_human_level_agi",
        "mode": "OBSERVE",
        "execution_authority": "none",
        "layers": layers,
        "ready_layer_count": ready_count,
        "total_layer_count": len(layers),
        "incomplete_layers": blockers,
        "consequential_autonomy_ready": False,
        "authority_expansion_requires_verified_revenue_loop": True,
    }


def review_learning_candidate(
    candidate: Mapping[str, Any],
) -> dict[str, Any]:
    """Gate self-improvement on verified outcome evidence and evaluation."""
    blockers: list[str] = []

    if candidate.get("verified_outcome") is not True:
        blockers.append("verified_outcome_required")
    if not _text(candidate.get("outcome_ref")):
        blockers.append("outcome_ref_required")
    if not _text(candidate.get("baseline_ref")):
        blockers.append("baseline_ref_required")
    if not _text(candidate.get("candidate_ref")):
        blockers.append("candidate_ref_required")
    if candidate.get("evaluation_passed") is not True:
        blockers.append("evaluation_not_passed")
    if candidate.get("shadow_passed") is not True:
        blockers.append("shadow_not_passed")
    if candidate.get("policy_review_passed") is not True:
        blockers.append("policy_review_not_passed")
    if candidate.get("synthetic_only") is True:
        blockers.append("synthetic_only_cannot_promote")

    return {
        "schema_version": "agi_learning_candidate.v1",
        "mode": "OBSERVE",
        "execution_authority": "none",
        "model_weight_mutation": False,
        "policy_mutation": False,
        "permission_expansion": False,
        "promotion_ready_for_human_review": not blockers,
        "blockers": blockers,
        "promotion_state": "PROPOSED" if blockers else "EVALUATED",
    }


FRONTIER_TASK_MODES = {
    "research",
    "analysis",
    "design",
    "invention",
    "engineering",
    "scientific_discovery",
    "operations",
    "decision",
    "learning",
    "creative",
}

PROBLEM_SOURCES = {
    "provided_data",
    "external_research",
    "from_scratch",
    "mixed",
}

SENSORY_INPUT_MODALITIES = {
    "text", "image", "video", "audio", "live_audio", "screen",
    "browser", "documents", "structured_data", "telemetry",
    "device_environment",
}

AUDIO_INTELLIGENCE_CAPABILITIES = {
    "speaker_diarization",
    "consented_enrolled_speaker_recognition",
    "background_sound_classification",
    "acoustic_event_detection",
    "foreground_background_separation",
    "overlapping_speech_detection",
    "speech_source_separation",
    "direction_of_arrival_estimation",
    "conversational_addressee_detection",
    "speaker_turn_tracking",
    "audio_confidence_calibration",
}

AFFECTIVE_INTELLIGENCE_CAPABILITIES = {
    "vocal_emotion_cue_estimation", "prosody_and_affect_change_detection",
    "vocal_stress_and_arousal_cue_detection", "distress_cue_detection",
    "emotion_context_fusion", "affect_uncertainty_calibration",
}

SAFETY_PERCEPTION_CAPABILITIES = {
    "cries_for_help_detection", "threatening_language_detection",
    "aggression_escalation_cue_detection", "alarm_and_siren_detection",
    "impact_and_collision_sound_detection", "glass_breaking_detection",
    "environmental_hazard_detection", "multimodal_situational_risk_assessment",
}

COGNITIVE_OUTPUT_MODALITIES = {
    "text", "speech", "visual", "file", "structured_data",
    "browser_action", "desktop_action", "application_action",
    "device_action",
}


def build_frontier_task_packet(
    *,
    task_id: str,
    objective: str,
    problem_statement: str,
    task_mode: str,
    problem_source: str,
    domain_hints: Sequence[str] = (),
    specialist_disciplines: Sequence[str] = (),
    evidence_refs: Sequence[str] = (),
    data_refs: Sequence[str] = (),
    constraints: Sequence[str] = (),
    acceptance_criteria: Sequence[str] = (),
    requested_artifacts: Sequence[str] = (),
    input_modalities: Sequence[str] = ("text",),
    output_modalities: Sequence[str] = ("text",),
    sensory_evidence_refs: Sequence[str] = (),
    requested_audio_capabilities: Sequence[str] = (),
    requested_affective_capabilities: Sequence[str] = (),
    requested_safety_capabilities: Sequence[str] = (),
) -> dict[str, Any]:
    """Create a universal, evidence-aware task intake packet.

    This contract accepts work in any domain, including tasks supplied with
    data, tasks requiring authorised research, and genuinely from-scratch
    creation. It classifies missing evidence explicitly and never creates
    execution authority or claims that requested specialists are available.
    """
    task_id = _text(task_id)
    objective = _text(objective)
    problem_statement = _text(problem_statement)
    task_mode = _text(task_mode).lower()
    problem_source = _text(problem_source).lower()

    if not task_id:
        raise ValueError("task_id required")
    if not objective:
        raise ValueError("objective required")
    if not problem_statement:
        raise ValueError("problem_statement required")
    if task_mode not in FRONTIER_TASK_MODES:
        raise ValueError("unsupported task_mode")
    if problem_source not in PROBLEM_SOURCES:
        raise ValueError("unsupported problem_source")

    def clean_items(values: Sequence[str], field: str) -> list[str]:
        if isinstance(values, (str, bytes)):
            raise ValueError(f"{field} must be a sequence of strings")
        cleaned = []
        for value in values:
            if not isinstance(value, str):
                raise ValueError(f"{field} entries must be strings")
            item = value.strip()
            if item and item not in cleaned:
                cleaned.append(item)
        return cleaned

    domains = clean_items(domain_hints, "domain_hints")
    disciplines = clean_items(specialist_disciplines, "specialist_disciplines")
    evidence = clean_items(evidence_refs, "evidence_refs")
    data = clean_items(data_refs, "data_refs")
    bounded_constraints = clean_items(constraints, "constraints")
    criteria = clean_items(acceptance_criteria, "acceptance_criteria")
    artifacts = clean_items(requested_artifacts, "requested_artifacts")
    inputs = [item.lower() for item in clean_items(input_modalities, "input_modalities")]
    outputs = [item.lower() for item in clean_items(output_modalities, "output_modalities")]
    sensory_refs = clean_items(sensory_evidence_refs, "sensory_evidence_refs")
    audio_capabilities = [
        item.lower() for item in clean_items(
            requested_audio_capabilities, "requested_audio_capabilities"
        )
    ]
    unsupported_audio = sorted(set(audio_capabilities) - AUDIO_INTELLIGENCE_CAPABILITIES)
    if unsupported_audio:
        raise ValueError(f"unsupported requested_audio_capabilities: {unsupported_audio}")
    if audio_capabilities and not ({"audio", "live_audio"} & set(inputs)):
        raise ValueError("audio capabilities require audio or live_audio input modality")
    affective_capabilities = [item.lower() for item in clean_items(requested_affective_capabilities, "requested_affective_capabilities")]
    unsupported_affective = sorted(set(affective_capabilities) - AFFECTIVE_INTELLIGENCE_CAPABILITIES)
    if unsupported_affective:
        raise ValueError(f"unsupported requested_affective_capabilities: {unsupported_affective}")
    if affective_capabilities and not ({"audio", "live_audio"} & set(inputs)):
        raise ValueError("affective capabilities require audio or live_audio input modality")
    safety_capabilities = [item.lower() for item in clean_items(requested_safety_capabilities, "requested_safety_capabilities")]
    unsupported_safety = sorted(set(safety_capabilities) - SAFETY_PERCEPTION_CAPABILITIES)
    if unsupported_safety:
        raise ValueError(f"unsupported requested_safety_capabilities: {unsupported_safety}")
    if safety_capabilities and not ({"audio", "live_audio", "image", "video", "device_environment"} & set(inputs)):
        raise ValueError("safety capabilities require audio, live_audio, image, video or device_environment input")

    unsupported_inputs = sorted(set(inputs) - SENSORY_INPUT_MODALITIES)
    unsupported_outputs = sorted(set(outputs) - COGNITIVE_OUTPUT_MODALITIES)
    if unsupported_inputs:
        raise ValueError(f"unsupported input_modalities: {unsupported_inputs}")
    if unsupported_outputs:
        raise ValueError(f"unsupported output_modalities: {unsupported_outputs}")
    if not inputs:
        raise ValueError("at least one input modality required")
    if not outputs:
        raise ValueError("at least one output modality required")

    if problem_source == "provided_data" and not data:
        raise ValueError("provided_data requires data_refs")
    if problem_source == "external_research" and not evidence:
        raise ValueError("external_research requires evidence_refs")
    if problem_source == "mixed" and not (data or evidence):
        raise ValueError("mixed source requires data_refs or evidence_refs")

    return {
        "schema_version": "empire_frontier_task.v1",
        "task_id": task_id,
        "scope": "universal_domain",
        "objective": objective,
        "problem_statement": problem_statement,
        "task_mode": task_mode,
        "problem_source": problem_source,
        "domain_hints": domains,
        "requested_specialist_disciplines": disciplines,
        "specialist_availability": "not_resolved",
        "evidence_refs": evidence,
        "data_refs": data,
        "evidence_state": "AVAILABLE" if evidence else "NOT_PROVIDED",
        "data_state": "AVAILABLE" if data else "NOT_PROVIDED",
        "constraints": bounded_constraints,
        "acceptance_criteria": criteria,
        "requested_artifacts": artifacts,
        "sensory_cognitive_interface": {
            "input_modalities": inputs,
            "output_modalities": outputs,
            "sensory_evidence_refs": sensory_refs,
            "perception_state": "REFERENCES_AVAILABLE" if sensory_refs else "NOT_PROVIDED",
            "eyes": "image/video/screen perception via declared input modalities",
            "ears": "audio/live-audio perception via declared input modalities",
            "hands": "browser/desktop/application/device action output; requires separate authority",
            "voice": "speech output via declared output modalities",
            "audio_intelligence": {
                "requested_capabilities": audio_capabilities,
                "availability": "not_resolved",
                "speaker_identity_policy": "consented_enrolment_only; otherwise anonymous speaker labels",
                "attribution_policy": "confidence_scored; unknown or overlapping speakers remain unresolved",
                "background_audio_policy": "classify non-speech acoustic events separately from speech; do not silently discard context",
                "live_processing_claimed": False,
            },
            "affective_intelligence": {
                "requested_capabilities": affective_capabilities,
                "availability": "not_resolved",
                "interpretation_policy": "probabilistic vocal cues; not proof of internal emotional state",
                "context_policy": "consider language, culture, individual variation and situational context",
                "diagnosis_or_mind_reading_claimed": False,
            },
            "safety_perception": {
                "requested_capabilities": safety_capabilities,
                "availability": "not_resolved",
                "risk_policy": "evidence_and_confidence_scored; distinguish detected cue from confirmed danger",
                "response_policy": "recommend proportionate protective action; external escalation requires authorised workflow",
                "live_monitoring_claimed": False,
            },
            "brain": "reasoning/planning/specialist selection remains separately evaluated",
        },
        "unknowns_must_remain_explicit": True,
        "research_and_execution_require_separate_authority": True,
        "execution_authority": "none",
        "execution_performed": False,
        "model_weight_mutation": False,
        "policy_mutation": False,
        "permission_expansion": False,
    }


def fuse_multimodal_perception_evidence(
    observations: Sequence[Mapping[str, Any]],
    *,
    evaluated_at: str | None = None,
    source_reliability: Mapping[str, float] | None = None,
) -> dict[str, Any]:
    """Fuse typed outputs from perception providers without performing inference.

    This is the control-plane bridge to ATHENA's cognitive fusion kernel. It
    preserves provider provenance and epistemic limits; it never grants action
    authority or treats a risk cue as a confirmed event.
    """
    from .cognitive_fusion import CognitiveFusionKernel, PerceptionObservation

    typed = [PerceptionObservation(**dict(item)) for item in observations]
    kernel = CognitiveFusionKernel(source_reliability=source_reliability)
    kernel.ingest_many(typed)
    return kernel.evaluate(evaluated_at)


def build_cognitive_attention_plan(
    candidates: Sequence[Mapping[str, Any]],
    *,
    evaluated_at: str,
    limit: int = 10,
) -> dict[str, Any]:
    """Rank explicit cognitive work candidates; never schedules or executes them.

    Signals are supplied by existing task/evidence owners. Missing optional
    signals contribute zero rather than being guessed. This is a transparent
    focus heuristic, not a learned policy or a claim of optimal attention.
    """
    from datetime import datetime, timezone

    if isinstance(candidates, (str, bytes)) or not isinstance(candidates, Sequence):
        raise ValueError("candidates_must_be_a_sequence")
    if len(candidates) > 500:
        raise ValueError("candidate_limit_exceeded")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 50:
        raise ValueError("limit_out_of_range")
    if not isinstance(evaluated_at, str) or not evaluated_at.strip():
        raise ValueError("evaluated_at_required")
    try:
        now = datetime.fromisoformat(evaluated_at.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("evaluated_at_invalid") from None
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("evaluated_at_must_be_timezone_aware")
    now = now.astimezone(timezone.utc)

    def score_unit(value: Any, field: str) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{field}_must_be_numeric")
        result = float(value)
        if not 0 <= result <= 1:
            raise ValueError(f"{field}_out_of_range")
        return result

    ranked = []
    seen = set()
    for row in candidates:
        if not isinstance(row, Mapping):
            raise ValueError("candidate_must_be_an_object")
        candidate_id = row.get("candidate_id")
        if not isinstance(candidate_id, str) or not candidate_id.strip():
            raise ValueError("candidate_id_required")
        candidate_id = candidate_id.strip()
        if candidate_id in seen:
            raise ValueError("duplicate_candidate_id")
        seen.add(candidate_id)

        priority = score_unit(row.get("priority", 0.0), "priority")
        uncertainty = score_unit(row.get("uncertainty", 0.0), "uncertainty")
        novelty = score_unit(row.get("novelty", 0.0), "novelty")
        pinned = row.get("user_pinned", False)
        blocked = row.get("blocked", False)
        if not isinstance(pinned, bool) or not isinstance(blocked, bool):
            raise ValueError("attention_flags_must_be_boolean")

        urgency = 0.0
        due_at = row.get("due_at")
        if due_at is not None:
            if not isinstance(due_at, str) or not due_at.strip():
                raise ValueError("due_at_invalid")
            try:
                due = datetime.fromisoformat(due_at.replace("Z", "+00:00"))
            except ValueError:
                raise ValueError("due_at_invalid") from None
            if due.tzinfo is None or due.utcoffset() is None:
                raise ValueError("due_at_must_be_timezone_aware")
            hours = (due.astimezone(timezone.utc) - now).total_seconds() / 3600
            urgency = 1.0 if hours <= 0 else (
                0.9 if hours <= 1 else 0.7 if hours <= 24
                else 0.4 if hours <= 168 else 0.1
            )

        age = row.get("seconds_since_review", 0.0)
        if isinstance(age, bool) or not isinstance(age, (int, float)) or age < 0:
            raise ValueError("seconds_since_review_invalid")
        staleness = min(float(age) / (7 * 24 * 3600), 1.0)
        components = {
            "priority": priority * 0.30,
            "deadline_urgency": urgency * 0.20,
            "uncertainty": uncertainty * 0.15,
            "blocked_unblock_value": (1.0 if blocked else 0.0) * 0.10,
            "founder_pinned": (1.0 if pinned else 0.0) * 0.15,
            "novelty": novelty * 0.05,
            "review_staleness": staleness * 0.05,
        }
        reasons = [key for key, value in components.items() if value > 0]
        refs = row.get("evidence_refs", [])
        if isinstance(refs, (str, bytes)) or not isinstance(refs, Sequence):
            raise ValueError("evidence_refs_must_be_a_sequence")
        if any(not isinstance(item, str) or not item.strip() for item in refs):
            raise ValueError("evidence_refs_invalid")
        ranked.append({
            "candidate_id": candidate_id,
            "objective": str(row.get("objective") or "").strip(),
            "attention_score": round(sum(components.values()), 6),
            "score_components": {key: round(value, 6) for key, value in components.items()},
            "reason_codes": reasons,
            "evidence_refs": list(dict.fromkeys(refs)),
            "blocked": blocked,
            "due_at": due_at,
        })

    ranked.sort(key=lambda item: (-item["attention_score"], item["candidate_id"]))
    selected = ranked[:limit]
    return {
        "schema_version": "athena.cognitive_attention.v1",
        "evaluated_at": now.isoformat(),
        "ranked_candidates": selected,
        "candidate_count": len(ranked),
        "selected_count": len(selected),
        "selection_policy": "explicit_weighted_signals_with_deterministic_ties",
        "missing_signals_policy": "zero_contribution_no_inference",
        "execution_authority": "none",
        "tasks_scheduled": False,
        "external_actions_performed": False,
        "persistence_performed": False,
        "calibration_warning": (
            "attention_score is a transparent prioritisation heuristic, "
            "not a probability or learned optimal policy"
        ),
    }



def review_task_verification_evidence(
    monitor_snapshot: Mapping[str, Any],
    *,
    task_key: str,
    evaluated_at: str,
    freshness_window_seconds: int = 1200,
) -> dict[str, Any]:
    """Review a task's actual Coder VERIFY report without promoting it to truth."""
    import re
    from datetime import datetime, timezone

    if not isinstance(monitor_snapshot, Mapping):
        raise ValueError("completion_monitor_snapshot_invalid")
    if monitor_snapshot.get("schema_version") != "empire.completion-task-monitor.v1":
        raise ValueError("completion_monitor_schema_mismatch")
    if monitor_snapshot.get("status") != "AVAILABLE" or monitor_snapshot.get("mode") != "OBSERVE":
        raise ValueError("completion_monitor_not_available")
    checklist = monitor_snapshot.get("checklist")
    if not isinstance(checklist, Mapping):
        raise ValueError("completion_monitor_checklist_invalid")
    if (
        monitor_snapshot.get("execution_authority") != "none"
        or monitor_snapshot.get("monitoring_not_dispatch") is not True
        or monitor_snapshot.get("automatic_checklist_mutation_allowed") is not False
        or checklist.get("checked_done_is_not_independent_production_proof") is not True
    ):
        raise ValueError("completion_monitor_authority_contract_invalid")
    if (
        not isinstance(task_key, str)
        or re.fullmatch(r"task_[0-9a-f]{24}", task_key) is None
    ):
        raise ValueError("task_key_invalid")
    if (
        isinstance(freshness_window_seconds, bool)
        or not isinstance(freshness_window_seconds, int)
        or not 1 <= freshness_window_seconds <= 86400
    ):
        raise ValueError("freshness_window_out_of_range")
    try:
        now = datetime.fromisoformat(evaluated_at.replace("Z", "+00:00"))
        monitor_time = datetime.fromisoformat(
            str(monitor_snapshot.get("generated_at")).replace("Z", "+00:00")
        )
    except (TypeError, ValueError):
        raise ValueError("completion_monitor_timestamp_invalid") from None
    if (
        now.tzinfo is None or now.utcoffset() is None
        or monitor_time.tzinfo is None or monitor_time.utcoffset() is None
    ):
        raise ValueError("completion_monitor_timestamp_must_be_aware")
    now = now.astimezone(timezone.utc)
    monitor_age = (now - monitor_time.astimezone(timezone.utc)).total_seconds()
    source_age = monitor_snapshot.get("source_age_seconds")
    if (
        monitor_age < -60 or monitor_age > 1200
        or isinstance(source_age, bool)
        or not isinstance(source_age, int)
        or not 0 <= source_age <= 1200
    ):
        raise ValueError("completion_monitor_snapshot_stale_or_future")
    rows = monitor_snapshot.get("items")
    if not isinstance(rows, Sequence) or isinstance(rows, (str, bytes)) or len(rows) > 2000:
        raise ValueError("completion_monitor_items_invalid")
    matches = [
        row for row in rows
        if isinstance(row, Mapping) and row.get("task_key") == task_key
    ]
    if len(matches) != 1:
        raise ValueError("completion_monitor_task_not_found_or_ambiguous")
    row = matches[0]
    item_id = row.get("item_id")
    job_id = row.get("verification_job_id")
    summary = row.get("verification_result_summary")
    if (
        not isinstance(item_id, str) or re.fullmatch(r"check_[0-9a-f]{16}", item_id) is None
        or not isinstance(job_id, str)
        or re.fullmatch(r"coder_job_[0-9a-f]{32}", job_id) is None
        or not isinstance(summary, Mapping)
    ):
        raise ValueError("task_verification_result_unavailable")
    if (
        summary.get("schema_version") != "empire.coder-verification-summary.v1"
        or summary.get("job_id") != job_id
        or summary.get("job_status") not in {"COMPLETED", "FAILED"}
        or summary.get("verdict") not in {
            "PASS", "PASS_WITH_WARNINGS", "FAIL", "TESTS_ONLY",
        }
        or summary.get("record_authenticity_verified") is not False
        or summary.get("production_outcome_verified") is not False
        or summary.get("execution_authority") != "none"
    ):
        raise ValueError("task_verification_summary_contract_invalid")
    check_count = summary.get("check_count")
    passed_count = summary.get("passed_check_count")
    failed_names = summary.get("failed_check_names")
    if (
        isinstance(check_count, bool) or not isinstance(check_count, int)
        or not 0 <= check_count <= 200
        or isinstance(passed_count, bool) or not isinstance(passed_count, int)
        or not 0 <= passed_count <= check_count
        or not isinstance(failed_names, list)
        or len(failed_names) != check_count - passed_count
        or any(not isinstance(name, str) or not name.strip() for name in failed_names)
        or isinstance(summary.get("warning_count"), bool)
        or not isinstance(summary.get("warning_count"), int)
        or not 0 <= summary.get("warning_count") <= 100
        or not isinstance(summary.get("tests"), list)
        or len(summary.get("tests")) > 200
        or any(
            not isinstance(test, str)
            or not test.startswith("tests/")
            or ".." in test.replace(chr(92), "/").split("/")
            or len(test) > 300
            for test in summary.get("tests")
        )
        or not isinstance(summary.get("verification_commands_present"), bool)
        or not isinstance(summary.get("substantive_validation_present"), bool)
    ):
        raise ValueError("task_verification_summary_metrics_invalid")
    report_hash = summary.get("report_sha256")
    if (
        not isinstance(report_hash, str)
        or re.fullmatch(r"[0-9a-f]{64}", report_hash) is None
        or summary.get("evidence_ref")
        != f"coder_job:{job_id}:verification:{report_hash}"
    ):
        raise ValueError("task_verification_report_digest_invalid")
    try:
        job_time = datetime.fromisoformat(
            str(summary.get("job_updated_at")).replace("Z", "+00:00")
        )
    except (TypeError, ValueError):
        raise ValueError("task_verification_timestamp_invalid") from None
    if job_time.tzinfo is None or job_time.utcoffset() is None:
        raise ValueError("task_verification_timestamp_must_be_aware")
    result_age = (now - job_time.astimezone(timezone.utc)).total_seconds()
    if result_age < -120:
        raise ValueError("task_verification_result_from_future")
    result_fresh = result_age <= freshness_window_seconds
    verdict = summary["verdict"]
    job_status = summary["job_status"]
    success_verdicts = {"PASS", "PASS_WITH_WARNINGS"}
    if (
        (job_status == "COMPLETED" and verdict not in success_verdicts | {"TESTS_ONLY"})
        or (job_status == "FAILED" and verdict in success_verdicts | {"TESTS_ONLY"})
    ):
        raise ValueError("task_verification_job_status_verdict_conflict")
    all_checks_passed = (
        job_status == "COMPLETED"
        and verdict in success_verdicts
        and check_count > 0
        and passed_count == check_count
        and not failed_names
    )
    evidence_ref = summary["evidence_ref"]
    claims = [
        {
            "claim_id": "coder_job_record",
            "claim_type": "observation",
            "statement": (
                f"The existing Coder queue records terminal VERIFY job {job_id} "
                f"with status {job_status} for this task."
            ),
            "confidence": 0.8,
            "evidence_refs": [evidence_ref],
        },
        {
            "claim_id": "verification_report_verdict",
            "claim_type": "observation",
            "statement": (
                f"The stored verification report records verdict {verdict}."
            ),
            "confidence": 0.8,
            "evidence_refs": [evidence_ref],
        },
        {
            "claim_id": "verification_report_checks",
            "claim_type": "observation",
            "statement": (
                f"The stored report contains {check_count} checks; "
                f"{passed_count} passed and {len(failed_names)} failed."
            ),
            "confidence": 0.8,
            "evidence_refs": [evidence_ref],
        },
    ]
    required = [
        "verification_job_bound_to_task",
        "terminal_job_record_present",
        "verification_report_present",
        "verification_commands_present",
        "substantive_validation_present",
        "all_verification_checks_passed",
        "verification_result_fresh",
    ]
    addressed = [
        "verification_job_bound_to_task",
        "terminal_job_record_present",
        "verification_report_present",
    ]
    if summary["verification_commands_present"]:
        addressed.append("verification_commands_present")
    if summary["substantive_validation_present"]:
        addressed.append("substantive_validation_present")
    if all_checks_passed:
        addressed.append("all_verification_checks_passed")
    if result_fresh:
        addressed.append("verification_result_fresh")
    unknowns = [
        "The local Coder job record has no cryptographic signer; record authenticity is not independently verified.",
        "ATHENA has not independently rerun the verification report.",
        "Passing code checks do not establish production deployment, runtime behaviour, customer acceptance or commercial outcome.",
    ]
    if not result_fresh:
        unknowns.append(
            "The verification result is historical and cannot certify the current code state."
        )
    if verdict == "TESTS_ONLY":
        unknowns.append(
            "TESTS_ONLY is narrower than the full verification contract."
        )
    if summary["warning_count"] > 0:
        unknowns.append(
            f"The recorded verification report contains {summary['warning_count']} warning(s)."
        )
    review = review_cognitive_result(
        result_id=f"task-verification:{task_key}:{job_id}",
        claims=claims,
        available_evidence_refs=[evidence_ref],
        required_criteria=required,
        addressed_criteria=addressed,
        known_unknowns=unknowns,
        minimum_confidence=0.65,
    )
    return {
        "schema_version": "athena.task-verification-evidence.v1",
        "status": "AVAILABLE",
        "task_key": task_key,
        "item_id": item_id,
        "task_state": row.get("state"),
        "verification": {
            "job_id": job_id,
            "job_status": job_status,
            "verdict": verdict,
            "job_updated_at": job_time.astimezone(timezone.utc).isoformat(),
            "result_age_seconds": int(max(0, result_age)),
            "freshness_window_seconds": freshness_window_seconds,
            "result_is_fresh": result_fresh,
            "check_count": check_count,
            "passed_check_count": passed_count,
            "failed_check_names": list(failed_names),
            "warning_count": summary["warning_count"],
            "verification_commands_present": summary["verification_commands_present"],
            "substantive_validation_present": summary["substantive_validation_present"],
            "tests": list(summary.get("tests") or []),
            "report_sha256": report_hash,
            "evidence_ref": evidence_ref,
        },
        "claims": claims,
        "review": review,
        "confidence_semantics": "heuristic confidence in the observed local record, not calibrated probability",
        "evidence_authenticity_verified": False,
        "production_outcome_verified": False,
        "execution_authority": "none",
        "actions_performed": False,
        "persistence_performed": False,
    }

def review_cognitive_result(
    *,
    result_id: str,
    claims: Sequence[Mapping[str, Any]],
    available_evidence_refs: Sequence[str],
    required_criteria: Sequence[str] = (),
    addressed_criteria: Sequence[str] = (),
    known_unknowns: Sequence[str] = (),
    minimum_confidence: float = 0.65,
) -> dict[str, Any]:
    """Perform a bounded metacognitive quality review of structured claims.

    This checks evidence linkage, explicit uncertainty, contradictions and
    acceptance-criteria coverage. It is not an independent verifier and never
    upgrades supplied claims or evidence to verified truth.
    """
    if not isinstance(result_id, str) or not result_id.strip():
        raise ValueError("result_id_required")
    for value, field in (
        (claims, "claims"),
        (available_evidence_refs, "available_evidence_refs"),
        (required_criteria, "required_criteria"),
        (addressed_criteria, "addressed_criteria"),
        (known_unknowns, "known_unknowns"),
    ):
        if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
            raise ValueError(f"{field}_must_be_a_sequence")
    if len(claims) > 500:
        raise ValueError("claim_limit_exceeded")
    if len(available_evidence_refs) > 2000:
        raise ValueError("evidence_ref_limit_exceeded")
    if isinstance(minimum_confidence, bool) or not isinstance(minimum_confidence, (int, float)) or not 0 <= minimum_confidence <= 1:
        raise ValueError("minimum_confidence_out_of_range")

    def clean_refs(values: Sequence[str], field: str) -> list[str]:
        if any(not isinstance(item, str) or not item.strip() for item in values):
            raise ValueError(f"{field}_contains_invalid_value")
        return list(dict.fromkeys(item.strip() for item in values))

    available = set(clean_refs(available_evidence_refs, "available_evidence_refs"))
    required = set(clean_refs(required_criteria, "required_criteria"))
    addressed = set(clean_refs(addressed_criteria, "addressed_criteria"))
    unknowns = clean_refs(known_unknowns, "known_unknowns")
    if not addressed.issubset(required):
        raise ValueError("addressed_criteria_not_required")

    allowed_types = {"observation", "inference", "prediction", "simulation", "hypothesis"}
    seen_ids: set[str] = set()
    claim_reviews = []
    unsupported_claims = []
    low_confidence_claims = []
    conflict_values: dict[str, set[str]] = {}

    for claim in claims:
        if not isinstance(claim, Mapping):
            raise ValueError("claim_must_be_an_object")
        claim_id = claim.get("claim_id")
        statement = claim.get("statement")
        claim_type = claim.get("claim_type")
        confidence = claim.get("confidence")
        if not isinstance(claim_id, str) or not claim_id.strip():
            raise ValueError("claim_id_required")
        claim_id = claim_id.strip()
        if claim_id in seen_ids:
            raise ValueError("duplicate_claim_id")
        seen_ids.add(claim_id)
        if not isinstance(statement, str) or not statement.strip():
            raise ValueError("claim_statement_required")
        if claim_type not in allowed_types:
            raise ValueError("claim_type_invalid")
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
            raise ValueError("claim_confidence_out_of_range")
        refs = clean_refs(claim.get("evidence_refs", []), "claim_evidence_refs")
        missing = sorted(set(refs) - available)
        if claim_type == "observation" and not refs:
            missing = ["<evidence_ref_required>"]
        if missing:
            unsupported_claims.append(claim_id)
        if confidence < minimum_confidence:
            low_confidence_claims.append(claim_id)
        conflict_group = claim.get("conflict_group")
        conflict_value = claim.get("conflict_value")
        if conflict_group is not None:
            if not isinstance(conflict_group, str) or not conflict_group.strip():
                raise ValueError("conflict_group_invalid")
            if not isinstance(conflict_value, str) or not conflict_value.strip():
                raise ValueError("conflict_value_required")
            conflict_values.setdefault(conflict_group.strip(), set()).add(conflict_value.strip())
        claim_reviews.append({
            "claim_id": claim_id,
            "claim_type": claim_type,
            "confidence": round(float(confidence), 6),
            "evidence_refs": refs,
            "missing_evidence_refs": missing,
            "evidence_linkage": "MISSING" if missing else ("LINKED_NOT_VERIFIED" if refs else "NO_REFERENCE_REQUIRED"),
            "confidence_state": "LOW" if confidence < minimum_confidence else "MEETS_REVIEW_FLOOR",
        })

    conflicts = [
        {"conflict_group": group, "competing_values": sorted(values), "status": "UNRESOLVED"}
        for group, values in sorted(conflict_values.items()) if len(values) > 1
    ]
    missing_criteria = sorted(required - addressed)
    issues = []
    if unsupported_claims:
        issues.append("claims_missing_available_evidence")
    if conflicts:
        issues.append("unresolved_contradictions")
    if missing_criteria:
        issues.append("acceptance_criteria_not_addressed")
    if low_confidence_claims:
        issues.append("low_confidence_claims")
    if unknowns:
        issues.append("known_unknowns_remain")

    state = "HOLD" if unsupported_claims or conflicts or missing_criteria else (
        "REVIEW_REQUIRED" if low_confidence_claims or unknowns else "READY_FOR_INDEPENDENT_REVIEW"
    )
    next_steps = []
    if unsupported_claims:
        next_steps.append("retrieve_or_remove_claims_without_matching_evidence")
    if conflicts:
        next_steps.append("obtain_discriminating_evidence_for_each_conflict")
    if missing_criteria:
        next_steps.append("address_remaining_acceptance_criteria")
    if low_confidence_claims:
        next_steps.append("seek_independent_or_higher_quality_observations")
    if unknowns:
        next_steps.append("resolve_or_explicitly_accept_remaining_unknowns")

    return {
        "schema_version": "athena.metacognitive_review.v1",
        "result_id": result_id.strip(),
        "review_state": state,
        "claim_reviews": claim_reviews,
        "unsupported_claim_ids": unsupported_claims,
        "low_confidence_claim_ids": low_confidence_claims,
        "unresolved_conflicts": conflicts,
        "missing_acceptance_criteria": missing_criteria,
        "known_unknowns": unknowns,
        "issue_codes": issues,
        "recommended_next_steps": next_steps,
        "independent_verification": "REQUIRED",
        "claims_verified": False,
        "evidence_authenticity_verified": False,
        "private_chain_of_thought_requested_or_persisted": False,
        "execution_authority": "none",
        "actions_performed": False,
        "persistence_performed": False,
    }


def compose_cognitive_feedback_loop(
    attention_plan: Mapping[str, Any],
    metacognitive_review: Mapping[str, Any],
    world_state: Mapping[str, Any],
    *,
    limit: int = 20,
) -> dict[str, Any]:
    """Compose attention, epistemic review and world context into a bounded
    investigation queue. This is a proposal interface, not an RSI executor.

    Inputs must be outputs from the existing control-plane/world-state owners.
    The function preserves uncertainty and provenance and grants no authority.
    """
    if not isinstance(attention_plan, Mapping) or attention_plan.get("schema_version") != "athena.cognitive_attention.v1":
        raise ValueError("attention_plan_schema_mismatch")
    if attention_plan.get("execution_authority") != "none":
        raise ValueError("attention_plan_authority_invalid")
    if not isinstance(metacognitive_review, Mapping) or metacognitive_review.get("schema_version") != "athena.metacognitive_review.v1":
        raise ValueError("metacognitive_review_schema_mismatch")
    if metacognitive_review.get("claims_verified") is not False or metacognitive_review.get("execution_authority") != "none":
        raise ValueError("metacognitive_review_authority_invalid")
    if not isinstance(world_state, Mapping) or world_state.get("schema_version") != "athena.cognitive_world_state.v1":
        raise ValueError("world_state_schema_mismatch")
    if world_state.get("execution_authority") != "none" or world_state.get("persistence_performed") is not False:
        raise ValueError("world_state_authority_invalid")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 50:
        raise ValueError("limit_out_of_range")

    ranked = attention_plan.get("ranked_candidates")
    if not isinstance(ranked, Sequence) or isinstance(ranked, (str, bytes)) or len(ranked) > 50:
        raise ValueError("attention_candidates_invalid")
    review_state = metacognitive_review.get("review_state")
    if review_state not in {"HOLD", "REVIEW_REQUIRED", "READY_FOR_INDEPENDENT_REVIEW"}:
        raise ValueError("metacognitive_review_state_invalid")

    issue_codes = metacognitive_review.get("issue_codes", [])
    if not isinstance(issue_codes, Sequence) or isinstance(issue_codes, (str, bytes)) or any(not isinstance(item, str) for item in issue_codes):
        raise ValueError("metacognitive_issue_codes_invalid")
    conflicts = world_state.get("conflicts", [])
    unknowns = world_state.get("unknowns", [])
    requests = world_state.get("requested_observations", [])
    for rows, field in ((conflicts, "world_conflicts"), (unknowns, "world_unknowns"), (requests, "requested_observations")):
        if not isinstance(rows, Sequence) or isinstance(rows, (str, bytes)) or len(rows) > 500:
            raise ValueError(f"{field}_invalid")
        if any(not isinstance(row, Mapping) for row in rows):
            raise ValueError(f"{field}_row_invalid")

    world_evidence_refs: set[str] = set()
    for entity in world_state.get("entities", []):
        if not isinstance(entity, Mapping):
            raise ValueError("world_entity_invalid")
        for claim in entity.get("claims", []):
            if not isinstance(claim, Mapping):
                raise ValueError("world_claim_invalid")
            refs = claim.get("evidence_refs", [])
            if not isinstance(refs, Sequence) or isinstance(refs, (str, bytes)) or any(not isinstance(ref, str) for ref in refs):
                raise ValueError("world_claim_evidence_refs_invalid")
            world_evidence_refs.update(ref for ref in refs if ref)

    queue = []
    for candidate in ranked:
        if not isinstance(candidate, Mapping):
            raise ValueError("attention_candidate_invalid")
        candidate_id = candidate.get("candidate_id")
        if not isinstance(candidate_id, str) or not candidate_id.strip():
            raise ValueError("attention_candidate_id_required")
        refs = candidate.get("evidence_refs", [])
        if not isinstance(refs, Sequence) or isinstance(refs, (str, bytes)) or any(not isinstance(ref, str) or not ref.strip() for ref in refs):
            raise ValueError("attention_candidate_evidence_refs_invalid")
        linked_world_refs = sorted(set(refs) & world_evidence_refs)
        reasons = list(issue_codes)
        if conflicts:
            reasons.append("world_state_unresolved_conflicts")
        if unknowns:
            reasons.append("world_state_contains_unknowns")
        if requests:
            reasons.append("world_state_requests_additional_observations")
        if review_state != "READY_FOR_INDEPENDENT_REVIEW":
            reasons.append("metacognitive_review_not_ready")
        if not linked_world_refs:
            reasons.append("candidate_world_evidence_link_not_established")
        if not reasons:
            continue
        queue.append({
            "candidate_id": candidate_id.strip(),
            "objective": str(candidate.get("objective") or "").strip(),
            "attention_score": candidate.get("attention_score"),
            "reviewed_result_id": metacognitive_review.get("result_id"),
            "review_state": review_state,
            "reason_codes": list(dict.fromkeys(reasons)),
            "candidate_evidence_refs": list(dict.fromkeys(refs)),
            "linked_world_evidence_refs": linked_world_refs,
            "investigation_state": "PROPOSED_NOT_RUN",
            "measurement_plan_required": True,
            "rsi_candidate_generation_authorized": False,
            "rsi_execution_authorized": False,
        })

    return {
        "schema_version": "athena.cognitive_feedback_loop.v1",
        "evaluated_at": attention_plan.get("evaluated_at"),
        "reviewed_result_id": metacognitive_review.get("result_id"),
        "world_state_generated_at": world_state.get("generated_at"),
        "world_state_source_evaluated_at": world_state.get("source_evaluated_at"),
        "world_state_state": world_state.get("state"),
        "investigation_queue": queue[:limit],
        "investigation_count": min(len(queue), limit),
        "queue_truncated": len(queue) > limit,
        "independent_verification_required": True,
        "evidence_authenticity_verified": False,
        "rsi_execution_authorized": False,
        "tasks_scheduled": False,
        "external_actions_performed": False,
        "persistence_performed": False,
        "execution_authority": "none",
    }


def build_attention_from_completion_monitor(
    monitor_snapshot: Mapping[str, Any],
    *,
    evaluated_at: str,
    limit: int = 10,
) -> dict[str, Any]:
    """Adapt the existing EmpireOS completion-task monitor into attention signals.

    The monitor remains the task-state owner. This adapter is read-only, accepts
    only a fresh OBSERVE snapshot, and never treats checklist state as proof of
    implementation, production behaviour or commercial outcome.
    """
    from datetime import datetime, timezone

    if not isinstance(monitor_snapshot, Mapping):
        raise ValueError("completion_monitor_snapshot_invalid")
    if monitor_snapshot.get("schema_version") != "empire.completion-task-monitor.v1":
        raise ValueError("completion_monitor_schema_mismatch")
    if monitor_snapshot.get("status") != "AVAILABLE" or monitor_snapshot.get("mode") != "OBSERVE":
        raise ValueError("completion_monitor_not_available")
    if (
        monitor_snapshot.get("execution_authority") != "none"
        or monitor_snapshot.get("monitoring_not_dispatch") is not True
        or monitor_snapshot.get("automatic_checklist_mutation_allowed") is not False
        or monitor_snapshot.get("checklist", {}).get("checked_done_is_not_independent_production_proof") is not True
    ):
        raise ValueError("completion_monitor_authority_contract_invalid")
    generated_at = monitor_snapshot.get("generated_at")
    try:
        generated = datetime.fromisoformat(str(generated_at).replace("Z", "+00:00"))
        evaluated = datetime.fromisoformat(evaluated_at.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        raise ValueError("completion_monitor_timestamp_invalid") from None
    if generated.tzinfo is None or evaluated.tzinfo is None:
        raise ValueError("completion_monitor_timestamp_must_be_aware")
    age = (evaluated.astimezone(timezone.utc) - generated.astimezone(timezone.utc)).total_seconds()
    if age < -60 or age > 1200:
        raise ValueError("completion_monitor_snapshot_stale_or_future")
    source_age = monitor_snapshot.get("source_age_seconds")
    if isinstance(source_age, bool) or not isinstance(source_age, int) or not 0 <= source_age <= 1200:
        raise ValueError("completion_monitor_source_stale")

    rows = monitor_snapshot.get("items")
    if not isinstance(rows, Sequence) or isinstance(rows, (str, bytes)) or len(rows) > 2000:
        raise ValueError("completion_monitor_items_invalid")
    candidates = []
    seen = set()
    blocked_states = {
        "BUILDER_PROVIDER_BLOCKED", "NEEDS_WIRING_OR_TEST_FIX",
        "FOUNDER_GATE", "REAL_WORLD_EVIDENCE_REQUIRED", "NEEDS_LIVE_PROOF",
        "REVIEW_PRIOR_ATTEMPT", "INDEPENDENT_REVIEW_REQUIRED_BEFORE_RETRY",
    }
    for row in rows:
        if not isinstance(row, Mapping):
            raise ValueError("completion_monitor_item_invalid")
        if row.get("attention_required") is not True:
            continue
        task_key = row.get("task_key")
        if not isinstance(task_key, str) or not task_key.startswith("task_") or len(task_key) != 29:
            raise ValueError("completion_monitor_task_key_invalid")
        if task_key in seen:
            raise ValueError("completion_monitor_duplicate_task")
        seen.add(task_key)
        priority_order = row.get("priority_order")
        if isinstance(priority_order, bool) or not isinstance(priority_order, int) or not 0 <= priority_order <= 7:
            raise ValueError("completion_monitor_priority_invalid")
        state_age = row.get("state_age_seconds")
        if isinstance(state_age, bool) or not isinstance(state_age, int) or state_age < 0:
            raise ValueError("completion_monitor_state_age_invalid")
        state = row.get("state")
        if not isinstance(state, str) or not state:
            raise ValueError("completion_monitor_state_invalid")
        section = row.get("section")
        task = row.get("task")
        if not isinstance(section, str) or not isinstance(task, str) or not section.strip() or not task.strip():
            raise ValueError("completion_monitor_task_text_invalid")
        evidence_ref = f"completion-monitor:{generated_at}:{task_key}"
        candidates.append({
            "candidate_id": task_key,
            "objective": f"{section.strip()}: {task.strip()}",
            "priority": round((7 - priority_order) / 7, 6),
            "blocked": state in blocked_states,
            "seconds_since_review": state_age,
            "evidence_refs": [evidence_ref],
        })

    plan = build_cognitive_attention_plan(candidates, evaluated_at=evaluated_at, limit=limit)
    return {
        **plan,
        "source_adapter": "empire.completion-task-monitor.v1",
        "source_generated_at": generated.astimezone(timezone.utc).isoformat(),
        "source_age_seconds": int(max(0, age)),
        "task_state_is_not_outcome_proof": True,
        "checklist_done_is_not_production_proof": True,
        "source_evidence_authenticity_independently_verified": False,
    }
