import pytest

from empire_os.agi_control_plane import (
    LAYERS,
    assess_agi_layer_readiness,
    build_cognitive_packet,
    review_learning_candidate,
)


def test_cognitive_packet_is_auditable_not_chain_of_thought():
    packet = build_cognitive_packet(
        task_id="task-1",
        goal="Choose the highest-value reversible next step.",
        evidence_refs=["evidence:market:1", "evidence:buyer:1"],
        world_state_ref="world:2026-09-20T00:00:00Z",
        memory_refs=[
            {"memory_type": "semantic", "ref": "memory:buyer-rules:v1"},
            {
                "memory_type": "outcome_conditioned",
                "ref": "outcome:1",
                "verified_outcome": True,
            },
        ],
        options=[
            {
                "option_id": "o1",
                "summary": "Prepare territory evidence pack.",
                "expected_value_cents": 50000,
                "expected_cost_cents": 5000,
                "risk_score": 0.1,
                "reversible": True,
                "required_authority": "none",
                "evidence_refs": ["evidence:market:1"],
            }
        ],
        selected_option_id="o1",
        verifier={
            "status": "passed",
            "evidence_supported": True,
            "policy_consistent": True,
            "freshness_verified": True,
            "independent": True,
        },
        policy={
            "status": "passed",
            "allowed": True,
            "approval_required": False,
        },
    )
    assert packet["authority_mode"] == "OBSERVE"
    assert packet["execution_ready"] is False
    assert packet["execution_performed"] is False
    assert packet["private_chain_of_thought_persisted"] is False
    assert packet["candidate_options"][0]["expected_gross_value_cents"] == 45000


def test_observe_mode_rejects_side_effect_request():
    with pytest.raises(ValueError, match="OBSERVE"):
        build_cognitive_packet(
            task_id="t",
            goal="g",
            evidence_refs=["e:1"],
            world_state_ref="world:1",
            authority_mode="OBSERVE",
            side_effect_class="external_communication",
        )


def test_outcome_conditioned_memory_requires_verified_outcome():
    with pytest.raises(ValueError, match="verified_outcome"):
        build_cognitive_packet(
            task_id="t",
            goal="g",
            evidence_refs=["e:1"],
            world_state_ref="world:1",
            memory_refs=[
                {
                    "memory_type": "outcome_conditioned",
                    "ref": "memory:fake",
                    "verified_outcome": False,
                }
            ],
        )


def test_guarded_execution_readiness_requires_verifier_and_policy():
    packet = build_cognitive_packet(
        task_id="task-2",
        goal="Execute one approved reversible action.",
        evidence_refs=["e:1"],
        world_state_ref="world:1",
        options=[{
            "option_id": "o1",
            "summary": "Approved external action",
            "reversible": True,
            "required_authority": "approved_external_send",
            "evidence_refs": ["e:1"],
        }],
        selected_option_id="o1",
        verifier={
            "status": "passed",
            "evidence_supported": True,
            "policy_consistent": True,
            "freshness_verified": True,
            "independent": True,
        },
        policy={
            "status": "passed",
            "allowed": True,
            "approval_required": True,
            "approval_present": True,
        },
        authority_mode="GUARDED_EXECUTE",
        side_effect_class="external_communication",
    )
    assert packet["execution_ready"] is True
    assert packet["execution_performed"] is False


def test_readiness_counts_explicit_layers_only():
    result = assess_agi_layer_readiness({})
    assert result["total_layer_count"] == len(LAYERS)
    assert result["ready_layer_count"] == 0
    assert result["consequential_autonomy_ready"] is False

    evidence = {
        "canonical_evidence": True,
        "source_provenance": True,
        "freshness": True,
    }
    grounded = assess_agi_layer_readiness(evidence)
    assert grounded["ready_layer_count"] == 1
    assert grounded["layers"][0]["layer"] == "grounding"
    assert grounded["layers"][0]["status"] == "READY"


def test_learning_candidate_requires_real_outcome_and_eval():
    blocked = review_learning_candidate({
        "synthetic_only": True,
        "evaluation_passed": True,
        "shadow_passed": True,
        "policy_review_passed": True,
    })
    assert blocked["promotion_ready_for_human_review"] is False
    assert "verified_outcome_required" in blocked["blockers"]
    assert "synthetic_only_cannot_promote" in blocked["blockers"]
    assert blocked["model_weight_mutation"] is False

    ready = review_learning_candidate({
        "verified_outcome": True,
        "outcome_ref": "outcome:1",
        "baseline_ref": "baseline:1",
        "candidate_ref": "candidate:1",
        "evaluation_passed": True,
        "shadow_passed": True,
        "policy_review_passed": True,
        "synthetic_only": False,
    })
    assert ready["promotion_ready_for_human_review"] is True
    assert ready["promotion_state"] == "EVALUATED"
    assert ready["permission_expansion"] is False



def test_frontier_task_packet_accepts_universal_data_driven_work():
    from empire_os.agi_control_plane import build_frontier_task_packet

    packet = build_frontier_task_packet(
        task_id="frontier-1",
        objective="Discover a lower-cost water treatment process.",
        problem_statement="Analyse supplied process measurements and identify testable improvements.",
        task_mode="scientific_discovery",
        problem_source="provided_data",
        domain_hints=["chemistry", "process engineering"],
        specialist_disciplines=["chemical engineering", "mathematics"],
        data_refs=["dataset:water-process:v1"],
        acceptance_criteria=["reproducible analysis", "measured cost comparison"],
        requested_artifacts=["research report", "experiment protocol"],
    )
    assert packet["scope"] == "universal_domain"
    assert packet["data_state"] == "AVAILABLE"
    assert packet["evidence_state"] == "NOT_PROVIDED"
    assert packet["specialist_availability"] == "not_resolved"
    assert packet["execution_authority"] == "none"
    assert packet["execution_performed"] is False


def test_frontier_task_packet_accepts_from_scratch_creation_without_fake_evidence():
    from empire_os.agi_control_plane import build_frontier_task_packet

    packet = build_frontier_task_packet(
        task_id="frontier-2",
        objective="Design a novel educational game.",
        problem_statement="Create an original concept and prototype specification from a blank brief.",
        task_mode="invention",
        problem_source="from_scratch",
        domain_hints=["education", "game design"],
        specialist_disciplines=["learning science", "interaction design"],
        requested_artifacts=["concept", "prototype specification"],
    )
    assert packet["problem_source"] == "from_scratch"
    assert packet["evidence_refs"] == []
    assert packet["evidence_state"] == "NOT_PROVIDED"
    assert packet["unknowns_must_remain_explicit"] is True
    assert packet["execution_authority"] == "none"


def test_frontier_task_packet_requires_real_inputs_for_declared_source_mode():
    from empire_os.agi_control_plane import build_frontier_task_packet

    with pytest.raises(ValueError, match="provided_data requires data_refs"):
        build_frontier_task_packet(
            task_id="frontier-3",
            objective="Analyse data.",
            problem_statement="No dataset was supplied.",
            task_mode="analysis",
            problem_source="provided_data",
        )


def test_frontier_task_packet_rejects_unknown_task_mode():
    from empire_os.agi_control_plane import build_frontier_task_packet

    with pytest.raises(ValueError, match="unsupported task_mode"):
        build_frontier_task_packet(
            task_id="frontier-4",
            objective="Do something.",
            problem_statement="A test problem.",
            task_mode="magic",
            problem_source="from_scratch",
        )


def test_frontier_task_packet_declares_sensory_inputs_and_action_outputs_without_granting_authority():
    from empire_os.agi_control_plane import build_frontier_task_packet

    packet = build_frontier_task_packet(
        task_id="frontier-senses-1",
        objective="Inspect a supplied screen recording and produce a spoken summary.",
        problem_statement="Understand visual and audio content and prepare an accessible response.",
        task_mode="analysis",
        problem_source="provided_data",
        data_refs=["media:screen-recording:1"],
        input_modalities=["video", "audio", "screen"],
        output_modalities=["speech", "text"],
        sensory_evidence_refs=["media:screen-recording:1"],
    )
    interface = packet["sensory_cognitive_interface"]
    assert interface["input_modalities"] == ["video", "audio", "screen"]
    assert interface["output_modalities"] == ["speech", "text"]
    assert interface["perception_state"] == "REFERENCES_AVAILABLE"
    assert interface["hands"].startswith("browser/desktop/application/device action")
    assert packet["execution_authority"] == "none"
    assert packet["execution_performed"] is False


def test_frontier_task_packet_rejects_undeclared_sensory_modality():
    from empire_os.agi_control_plane import build_frontier_task_packet

    with pytest.raises(ValueError, match="unsupported input_modalities"):
        build_frontier_task_packet(
            task_id="frontier-senses-2",
            objective="Perceive unknown input.",
            problem_statement="Reject an unsupported modality.",
            task_mode="analysis",
            problem_source="from_scratch",
            input_modalities=["telepathy"],
        )



def test_frontier_audio_contract_covers_speakers_background_and_conversation():
    from empire_os.agi_control_plane import build_frontier_task_packet

    packet = build_frontier_task_packet(
        task_id="frontier-audio-1",
        objective="Understand a live multi-person conversation in a noisy room.",
        problem_statement="Separate speakers, identify background sounds and determine who is addressing the assistant.",
        task_mode="analysis",
        problem_source="from_scratch",
        input_modalities=["live_audio"],
        output_modalities=["speech", "text"],
        requested_audio_capabilities=[
            "speaker_diarization",
            "consented_enrolled_speaker_recognition",
            "background_sound_classification",
            "overlapping_speech_detection",
            "speech_source_separation",
            "conversational_addressee_detection",
            "audio_confidence_calibration",
        ],
    )
    audio = packet["sensory_cognitive_interface"]["audio_intelligence"]
    assert audio["availability"] == "not_resolved"
    assert audio["speaker_identity_policy"].startswith("consented_enrolment_only")
    assert audio["attribution_policy"].startswith("confidence_scored")
    assert audio["background_audio_policy"].startswith("classify non-speech")
    assert audio["live_processing_claimed"] is False
    assert packet["execution_authority"] == "none"


def test_frontier_audio_contract_rejects_audio_features_without_audio_input():
    from empire_os.agi_control_plane import build_frontier_task_packet

    with pytest.raises(ValueError, match="require audio or live_audio"):
        build_frontier_task_packet(
            task_id="frontier-audio-2",
            objective="Identify speakers.",
            problem_statement="Audio capabilities cannot be requested without audio input.",
            task_mode="analysis",
            problem_source="from_scratch",
            input_modalities=["text"],
            requested_audio_capabilities=["speaker_diarization"],
        )


def test_frontier_audio_contract_rejects_unknown_audio_capability():
    from empire_os.agi_control_plane import build_frontier_task_packet

    with pytest.raises(ValueError, match="unsupported requested_audio_capabilities"):
        build_frontier_task_packet(
            task_id="frontier-audio-3",
            objective="Identify speakers.",
            problem_statement="Reject an undeclared audio capability.",
            task_mode="analysis",
            problem_source="from_scratch",
            input_modalities=["audio"],
            requested_audio_capabilities=["mind_reading"],
        )


def test_frontier_affective_contract_treats_emotion_as_uncertain_vocal_cues():
    from empire_os.agi_control_plane import build_frontier_task_packet

    packet = build_frontier_task_packet(
        task_id="frontier-affect-1", objective="Estimate emotional cues in a conversation.",
        problem_statement="Assess vocal affect without claiming to know internal emotional states.",
        task_mode="analysis", problem_source="from_scratch", input_modalities=["live_audio"],
        requested_affective_capabilities=["vocal_emotion_cue_estimation", "prosody_and_affect_change_detection", "distress_cue_detection", "affect_uncertainty_calibration"],
    )
    affect = packet["sensory_cognitive_interface"]["affective_intelligence"]
    assert affect["availability"] == "not_resolved"
    assert "not proof" in affect["interpretation_policy"]
    assert affect["diagnosis_or_mind_reading_claimed"] is False
    assert packet["execution_authority"] == "none"


def test_frontier_safety_contract_covers_audio_and_environmental_dangers():
    from empire_os.agi_control_plane import build_frontier_task_packet

    packet = build_frontier_task_packet(
        task_id="frontier-safety-1", objective="Detect potential environmental danger.",
        problem_statement="Recognise distress calls, threats, alarms and physical hazard cues.",
        task_mode="analysis", problem_source="from_scratch", input_modalities=["live_audio", "video"],
        requested_safety_capabilities=["cries_for_help_detection", "threatening_language_detection", "aggression_escalation_cue_detection", "alarm_and_siren_detection", "impact_and_collision_sound_detection", "glass_breaking_detection", "multimodal_situational_risk_assessment"],
    )
    safety = packet["sensory_cognitive_interface"]["safety_perception"]
    assert safety["availability"] == "not_resolved"
    assert "confidence_scored" in safety["risk_policy"]
    assert "authorised workflow" in safety["response_policy"]
    assert safety["live_monitoring_claimed"] is False


def test_frontier_affective_contract_requires_audio_input():
    from empire_os.agi_control_plane import build_frontier_task_packet

    with pytest.raises(ValueError, match="require audio or live_audio"):
        build_frontier_task_packet(
            task_id="frontier-affect-2", objective="Estimate vocal emotion.",
            problem_statement="Reject affective analysis without audio.",
            task_mode="analysis", problem_source="from_scratch", input_modalities=["text"],
            requested_affective_capabilities=["vocal_emotion_cue_estimation"],
        )

def test_control_plane_fuses_perception_outputs_through_cognitive_kernel():
    from empire_os.agi_control_plane import fuse_multimodal_perception_evidence

    result = fuse_multimodal_perception_evidence(
        [
            {
                "observation_id": "audio-1", "modality": "audio",
                "subject_ref": "scene:1", "predicate": "hazard_cue",
                "value": "glass_breaking", "confidence": 0.9,
                "observed_at": "2026-12-27T12:00:00Z", "source_id": "audio-model",
                "evidence_ref": "media:audio:1",
            },
            {
                "observation_id": "vision-1", "modality": "video",
                "subject_ref": "scene:1", "predicate": "hazard_cue",
                "value": "glass_breaking", "confidence": 0.9,
                "observed_at": "2026-12-27T12:00:00Z", "source_id": "vision-model",
                "evidence_ref": "media:video:1",
            },
        ],
        evaluated_at="2026-12-27T12:00:00Z",
    )
    assert result["risk_assessments"][0]["status"] == "CORROBORATED_CUE"
    assert result["risk_assessments"][0]["confirmed_danger"] is False
    assert result["execution_authority"] == "none"


def test_control_plane_rejects_unconsented_speaker_identity_evidence():
    from empire_os.agi_control_plane import fuse_multimodal_perception_evidence

    with pytest.raises(ValueError, match="explicit enrolment consent"):
        fuse_multimodal_perception_evidence([{
            "observation_id": "speaker-1", "modality": "audio",
            "subject_ref": "scene:1", "predicate": "speaker_identity",
            "value": "known-person", "confidence": 0.99,
            "observed_at": "2026-12-27T12:00:00Z", "source_id": "speaker-model",
            "evidence_ref": "media:audio:1", "speaker_ref": "speaker:known",
            "identity_consent": False,
        }])


def test_cognitive_attention_prioritises_explicit_deadline_and_founder_pin():
    from empire_os.agi_control_plane import build_cognitive_attention_plan

    result = build_cognitive_attention_plan(
        [
            {"candidate_id": "later", "priority": 0.4, "due_at": "2027-01-10T00:00:00Z"},
            {"candidate_id": "pinned", "priority": 0.2, "user_pinned": True},
            {"candidate_id": "urgent", "priority": 0.5, "due_at": "2026-12-28T01:30:00Z"},
        ],
        evaluated_at="2026-12-28T01:00:00Z",
    )
    ids = [row["candidate_id"] for row in result["ranked_candidates"]]
    assert ids[0] == "urgent"
    assert ids.index("pinned") < ids.index("later")
    assert result["execution_authority"] == "none"
    assert result["tasks_scheduled"] is False


def test_cognitive_attention_is_deterministic_and_reports_evidence():
    from empire_os.agi_control_plane import build_cognitive_attention_plan

    candidate = {
        "candidate_id": "research-1", "objective": "Resolve an uncertainty",
        "uncertainty": 0.8, "novelty": 0.5, "seconds_since_review": 604800,
        "evidence_refs": ["evidence:1"],
    }
    first = build_cognitive_attention_plan(
        [candidate], evaluated_at="2026-12-28T01:00:00Z"
    )
    second = build_cognitive_attention_plan(
        [candidate], evaluated_at="2026-12-28T01:00:00Z"
    )
    assert first == second
    row = first["ranked_candidates"][0]
    assert row["evidence_refs"] == ["evidence:1"]
    assert "uncertainty" in row["reason_codes"]
    assert first["persistence_performed"] is False


def test_cognitive_attention_rejects_duplicate_ids_and_unbounded_scores():
    from empire_os.agi_control_plane import build_cognitive_attention_plan

    with pytest.raises(ValueError, match="duplicate_candidate_id"):
        build_cognitive_attention_plan(
            [{"candidate_id": "same"}, {"candidate_id": "same"}],
            evaluated_at="2026-12-28T01:00:00Z",
        )
    with pytest.raises(ValueError, match="priority_out_of_range"):
        build_cognitive_attention_plan(
            [{"candidate_id": "bad", "priority": 2}],
            evaluated_at="2026-12-28T01:00:00Z",
        )


def test_cognitive_attention_requires_timezone_aware_timestamps():
    from empire_os.agi_control_plane import build_cognitive_attention_plan

    with pytest.raises(ValueError, match="evaluated_at_must_be_timezone_aware"):
        build_cognitive_attention_plan(
            [{"candidate_id": "task-1"}], evaluated_at="2026-12-28T01:00:00"
        )


def test_metacognitive_review_holds_unsupported_claims_and_contradictions():
    from empire_os.agi_control_plane import review_cognitive_result

    result = review_cognitive_result(
        result_id="answer-1",
        claims=[
            {"claim_id": "c1", "statement": "A occurred", "claim_type": "observation",
             "confidence": 0.9, "evidence_refs": ["evidence:missing"],
             "conflict_group": "event-a", "conflict_value": "occurred"},
            {"claim_id": "c2", "statement": "A did not occur", "claim_type": "inference",
             "confidence": 0.8, "evidence_refs": ["evidence:1"],
             "conflict_group": "event-a", "conflict_value": "not_occurred"},
        ],
        available_evidence_refs=["evidence:1"],
        required_criteria=["source_check", "counterevidence"],
        addressed_criteria=["source_check"],
    )
    assert result["review_state"] == "HOLD"
    assert result["unsupported_claim_ids"] == ["c1"]
    assert result["unresolved_conflicts"][0]["status"] == "UNRESOLVED"
    assert result["missing_acceptance_criteria"] == ["counterevidence"]
    assert result["claims_verified"] is False
    assert result["execution_authority"] == "none"


def test_metacognitive_review_allows_independent_review_but_never_self_verifies():
    from empire_os.agi_control_plane import review_cognitive_result

    result = review_cognitive_result(
        result_id="answer-2",
        claims=[{"claim_id": "c1", "statement": "The source states X",
                 "claim_type": "observation", "confidence": 0.9,
                 "evidence_refs": ["source:1"]}],
        available_evidence_refs=["source:1"],
        required_criteria=["source_check"],
        addressed_criteria=["source_check"],
    )
    assert result["review_state"] == "READY_FOR_INDEPENDENT_REVIEW"
    assert result["independent_verification"] == "REQUIRED"
    assert result["claims_verified"] is False
    assert result["evidence_authenticity_verified"] is False


def test_metacognitive_review_flags_low_confidence_and_known_unknowns():
    from empire_os.agi_control_plane import review_cognitive_result

    result = review_cognitive_result(
        result_id="answer-3",
        claims=[{"claim_id": "c1", "statement": "Possible explanation",
                 "claim_type": "hypothesis", "confidence": 0.4,
                 "evidence_refs": []}],
        available_evidence_refs=[],
        known_unknowns=["No independent measurement"],
    )
    assert result["review_state"] == "REVIEW_REQUIRED"
    assert result["low_confidence_claim_ids"] == ["c1"]
    assert "known_unknowns_remain" in result["issue_codes"]


def test_metacognitive_review_rejects_untyped_claims_and_bad_criteria():
    from empire_os.agi_control_plane import review_cognitive_result

    with pytest.raises(ValueError, match="claim_type_invalid"):
        review_cognitive_result(
            result_id="answer-4",
            claims=[{"claim_id": "c1", "statement": "Claim", "claim_type": "fact",
                     "confidence": 0.8, "evidence_refs": []}],
            available_evidence_refs=[],
        )
    with pytest.raises(ValueError, match="addressed_criteria_not_required"):
        review_cognitive_result(
            result_id="answer-5", claims=[], available_evidence_refs=[],
            addressed_criteria=["not-required"],
        )


def test_cognitive_feedback_loop_composes_attention_review_and_world_state():
    from empire_os.agi_control_plane import compose_cognitive_feedback_loop

    attention = {
        "schema_version": "athena.cognitive_attention.v1",
        "evaluated_at": "2026-12-28T00:00:00+00:00",
        "ranked_candidates": [{
            "candidate_id": "task-1", "objective": "Investigate model accuracy",
            "attention_score": 0.8, "evidence_refs": ["ev-1"],
        }],
        "execution_authority": "none",
    }
    review = {
        "schema_version": "athena.metacognitive_review.v1",
        "result_id": "result-1", "review_state": "REVIEW_REQUIRED",
        "issue_codes": ["low_confidence_claims"], "claims_verified": False,
        "execution_authority": "none",
    }
    world = {
        "schema_version": "athena.cognitive_world_state.v1",
        "generated_at": "2026-12-28T00:00:01+00:00",
        "source_evaluated_at": "2026-12-28T00:00:00+00:00",
        "state": "EVIDENCE_PRESENT", "entities": [{"claims": [{"evidence_refs": ["ev-1"]}]}],
        "conflicts": [], "unknowns": [], "requested_observations": [],
        "execution_authority": "none", "persistence_performed": False,
    }
    result = compose_cognitive_feedback_loop(attention, review, world)
    item = result["investigation_queue"][0]
    assert item["candidate_id"] == "task-1"
    assert item["linked_world_evidence_refs"] == ["ev-1"]
    assert "low_confidence_claims" in item["reason_codes"]
    assert item["measurement_plan_required"] is True
    assert item["rsi_execution_authorized"] is False
    assert result["execution_authority"] == "none"
    assert result["persistence_performed"] is False


def test_cognitive_feedback_loop_preserves_world_unknowns_and_conflicts():
    from empire_os.agi_control_plane import compose_cognitive_feedback_loop

    attention = {
        "schema_version": "athena.cognitive_attention.v1", "evaluated_at": "2026-12-28T00:00:00+00:00",
        "ranked_candidates": [{"candidate_id": "task-2", "evidence_refs": []}],
        "execution_authority": "none",
    }
    review = {
        "schema_version": "athena.metacognitive_review.v1", "result_id": "result-2",
        "review_state": "HOLD", "issue_codes": ["unresolved_contradictions"],
        "claims_verified": False, "execution_authority": "none",
    }
    world = {
        "schema_version": "athena.cognitive_world_state.v1", "generated_at": "t2",
        "source_evaluated_at": "t1", "state": "UNKNOWN", "entities": [],
        "conflicts": [{"status": "UNRESOLVED_CONFLICT"}],
        "unknowns": [{"kind": "no_supported_world_observations"}],
        "requested_observations": [{"reason": "more evidence"}],
        "execution_authority": "none", "persistence_performed": False,
    }
    result = compose_cognitive_feedback_loop(attention, review, world)
    reasons = result["investigation_queue"][0]["reason_codes"]
    assert "world_state_unresolved_conflicts" in reasons
    assert "world_state_contains_unknowns" in reasons
    assert "world_state_requests_additional_observations" in reasons
    assert "candidate_world_evidence_link_not_established" in reasons


def test_cognitive_feedback_loop_rejects_authority_or_schema_mismatch():
    import pytest
    from empire_os.agi_control_plane import compose_cognitive_feedback_loop

    attention = {"schema_version": "wrong", "execution_authority": "none", "ranked_candidates": []}
    review = {"schema_version": "athena.metacognitive_review.v1", "review_state": "HOLD", "claims_verified": False, "execution_authority": "none"}
    world = {"schema_version": "athena.cognitive_world_state.v1", "execution_authority": "none", "persistence_performed": False}
    with pytest.raises(ValueError, match="attention_plan_schema_mismatch"):
        compose_cognitive_feedback_loop(attention, review, world)
    attention["schema_version"] = "athena.cognitive_attention.v1"
    attention["execution_authority"] = "GUARDED_EXECUTE"
    with pytest.raises(ValueError, match="attention_plan_authority_invalid"):
        compose_cognitive_feedback_loop(attention, review, world)


def test_completion_monitor_adapter_maps_existing_task_state_without_claiming_outcomes():
    from empire_os.agi_control_plane import build_attention_from_completion_monitor

    monitor = {
        "schema_version": "empire.completion-task-monitor.v1",
        "status": "AVAILABLE", "mode": "OBSERVE",
        "generated_at": "2026-12-28T01:00:00Z", "source_age_seconds": 10,
        "execution_authority": "none", "monitoring_not_dispatch": True,
        "automatic_checklist_mutation_allowed": False,
        "checklist": {"checked_done_is_not_independent_production_proof": True},
        "items": [{
            "task_key": "task_" + "a" * 24, "section": "ATHENA",
            "task": "Connect task outcomes", "state": "NEEDS_WIRING_OR_TEST_FIX",
            "priority_order": 1, "state_age_seconds": 3600,
            "attention_required": True,
        }],
    }
    result = build_attention_from_completion_monitor(
        monitor, evaluated_at="2026-12-28T01:01:00Z"
    )
    candidate = result["ranked_candidates"][0]
    assert candidate["candidate_id"] == "task_" + "a" * 24
    assert candidate["blocked"] is True
    assert candidate["score_components"]["priority"] > 0
    assert candidate["evidence_refs"][0].startswith("completion-monitor:")
    assert result["task_state_is_not_outcome_proof"] is True
    assert result["checklist_done_is_not_production_proof"] is True
    assert result["execution_authority"] == "none"


def test_completion_monitor_adapter_holds_stale_or_authority_mismatched_snapshots():
    import pytest
    from empire_os.agi_control_plane import build_attention_from_completion_monitor

    monitor = {
        "schema_version": "empire.completion-task-monitor.v1",
        "status": "AVAILABLE", "mode": "OBSERVE",
        "generated_at": "2026-12-28T00:00:00Z", "source_age_seconds": 10,
        "execution_authority": "none", "monitoring_not_dispatch": True,
        "automatic_checklist_mutation_allowed": False,
        "checklist": {"checked_done_is_not_independent_production_proof": True},
        "items": [],
    }
    with pytest.raises(ValueError, match="completion_monitor_snapshot_stale_or_future"):
        build_attention_from_completion_monitor(monitor, evaluated_at="2026-12-28T01:00:00Z")
    monitor["generated_at"] = "2026-12-28T01:00:00Z"
    monitor["execution_authority"] = "GUARDED_EXECUTE"
    with pytest.raises(ValueError, match="completion_monitor_authority_contract_invalid"):
        build_attention_from_completion_monitor(monitor, evaluated_at="2026-12-28T01:00:01Z")
