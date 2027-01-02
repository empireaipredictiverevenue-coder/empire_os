import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from empire_os.agi_control_api import create_agi_control_router
from empire_os.agi_control_plane import (
    build_frontier_task_packet,
    fuse_multimodal_perception_evidence,
)
from empire_os.cognitive_planner import (
    build_deliberative_plan,
    run_cognitive_cycle_preview,
)
from empire_os.cognitive_world_state import build_cognitive_world_state


EVAL = "2026-12-28T12:00:00Z"

SPECIALISTS = [
    {
        "discipline": "acoustic analysis",
        "available": True,
        "owner": "skillforge:acoustic-analysis",
        "evidence_ref": "registry:skillforge:acoustic-analysis:v1",
    }
]


def make_task(**overrides):
    kwargs = {
        "task_id": "athena-plan-1",
        "objective": "Assess an acoustic event hypothesis and plan a safe follow-up.",
        "problem_statement": (
            "Decide whether the supplied audio evidence supports the event "
            "hypothesis and plan the next bounded step."
        ),
        "task_mode": "analysis",
        "problem_source": "mixed",
        "domain_hints": ["acoustics", "safety"],
        "evidence_refs": ["evidence:brief:1"],
        "data_refs": ["media:audio:1"],
        "sensory_evidence_refs": ["media:audio:1"],
        "constraints": ["no external escalation"],
        "acceptance_criteria": ["corroborated event assessment", "safe next step"],
        "requested_artifacts": ["assessment report"],
        "input_modalities": ["text", "audio"],
        "output_modalities": ["text"],
    }
    kwargs.update(overrides)
    return build_frontier_task_packet(**kwargs)


def make_option(**overrides):
    base = {
        "option_id": "opt-review",
        "summary": "Review grounded audio evidence and prepare an assessment report.",
        "rationale": "Uses only grounded evidence in a reversible internal analysis step.",
        "reversible": True,
        "risk_score": 0.2,
        "required_authority_mode": "OBSERVE",
        "side_effect_class": "none",
        "required_capabilities": ["evidence.read"],
        "assumptions": ["supplied evidence is authentic for preview purposes"],
        "stop_conditions": ["stop if evidence is missing or conflicting"],
        "evidence_refs": ["evidence:brief:1", "media:audio:1"],
        "addresses_criteria": ["corroborated event assessment", "safe next step"],
        "produces": ["assessment report"],
        "required_world_conditions": [],
        "steps": [
            {
                "step_id": "s1",
                "description": "Review the supplied acoustic evidence.",
                "depends_on": [],
                "specialist_discipline": "acoustic analysis",
                "required_capabilities": ["evidence.read"],
                "evidence_refs": ["media:audio:1"],
                "produces": [],
            },
            {
                "step_id": "s2",
                "description": "Draft the assessment report.",
                "depends_on": ["s1"],
                "required_capabilities": ["evidence.read"],
                "evidence_refs": ["evidence:brief:1"],
                "produces": ["assessment report"],
            },
        ],
    }
    base.update(overrides)
    return base


def plan_kwargs(**overrides):
    kwargs = {
        "available_specialists": SPECIALISTS,
        "granted_capabilities": ["evidence.read"],
        "evaluated_at": EVAL,
    }
    kwargs.update(overrides)
    return kwargs


def observation(
    observation_id, modality, source_id, subject, predicate, value, confidence,
    evidence_ref,
):
    return {
        "observation_id": observation_id,
        "modality": modality,
        "source_id": source_id,
        "subject_ref": subject,
        "predicate": predicate,
        "value": value,
        "confidence": confidence,
        "observed_at": EVAL,
        "evidence_ref": evidence_ref,
    }


def test_plan_selects_reversible_grounded_option_and_orders_dependencies():
    reversed_steps = [make_option()["steps"][1], make_option()["steps"][0]]
    reversible = make_option(steps=reversed_steps, risk_score=0.2)
    aggressive = make_option(
        option_id="opt-quick-claim",
        summary="Assert the event immediately without full review.",
        reversible=False,
        risk_score=0.9,
    )
    result = build_deliberative_plan(
        make_task(), [aggressive, reversible], **plan_kwargs()
    )
    assert result["plan_state"] == "READY_FOR_INDEPENDENT_REVIEW"
    assert result["selected_option_id"] == "opt-review"
    assert result["eligible_option_ids"] == ["opt-review", "opt-quick-claim"]
    assert [row["rank"] for row in result["ranking"]] == [1, 2]
    assert result["selected_plan"]["dependency_order"] == ["s1", "s2"]
    assert [
        step["step_id"] for step in result["selected_plan"]["steps"]
    ] == ["s1", "s2"]
    assert result["selected_addressed_criteria"] == [
        "corroborated event assessment", "safe next step"
    ]
    assert result["selected_unaddressed_criteria"] == []
    assert result["memory_query"]["task_type"] == "planning"
    assert result["memory_query"]["task_id"] == "athena-plan-1"
    assert result["plan_ref"].startswith("athena-plan:")
    assert result["execution_authority"] == "none"
    assert result["execution_ready"] is False
    assert result["execution_performed"] is False
    assert result["tasks_scheduled"] is False
    assert result["persistence_performed"] is False
    assert result["external_actions_performed"] is False
    assert result["model_inference_performed"] is False
    assert result["private_chain_of_thought_persisted"] is False


def test_plan_holds_option_with_ungrounded_evidence_and_reports_gap():
    fabricated = make_option(
        option_id="opt-fabricated",
        evidence_refs=["evidence:fabricated:99"],
        steps=[{
            "step_id": "s1",
            "description": "Rely on a claim without supplied evidence.",
            "depends_on": [],
            "required_capabilities": ["evidence.read"],
            "evidence_refs": ["evidence:fabricated:99"],
            "produces": ["assessment report"],
        }],
    )
    result = build_deliberative_plan(make_task(), [fabricated], **plan_kwargs())
    assert result["plan_state"] == "HELD"
    assert result["selected_option_id"] is None
    option = result["options"][0]
    assert option["status"] == "HELD"
    assert (
        "evidence_ref_not_in_grounding_scope:evidence:fabricated:99"
        in option["blockers"]
    )
    assert (
        "attach_missing_evidence_to_task_or_remove_claim"
        in result["next_evidence_steps"]
    )
    assert result["execution_performed"] is False


def test_plan_evaluates_world_state_conditions_without_upgrading_hypotheses_to_truth():
    observations = [
        observation(
            "obs-audio-1", "audio", "moss-audio", "scene:entry",
            "acoustic_event", "glass_breaking", 0.9, "media:audio:1",
        ),
        observation(
            "obs-video-1", "video", "vision-event", "scene:entry",
            "acoustic_event", "glass_breaking", 0.85, "media:video:1",
        ),
    ]
    fusion = fuse_multimodal_perception_evidence(observations, evaluated_at=EVAL)
    world = build_cognitive_world_state(fusion, generated_at=EVAL)
    conditional = make_option(
        required_world_conditions=[{
            "subject_ref": "scene:entry",
            "predicate": "acoustic_event",
            "value": "glass_breaking",
            "min_support_score": 0.8,
            "min_independent_source_count": 2,
        }]
    )
    result = build_deliberative_plan(
        make_task(), [conditional], world_state=world, **plan_kwargs()
    )
    assert result["plan_state"] == "READY_FOR_INDEPENDENT_REVIEW"
    check = result["selected_plan"]["world_condition_checks"][0]
    assert check["status"] == "SUPPORTED_HYPOTHESIS"
    assert check["matched_epistemic_status"] == "SUPPORTED_HYPOTHESIS"
    assert check["matched_independent_source_count"] == 2
    assert check["claim_is_verified_truth"] is False
    assert result["world_state_trace"]["hypotheses_are_not_verified_truth"] is True
    assert result["evidence_authenticity_verified"] is False

    unsupported = make_option(
        required_world_conditions=[{
            "subject_ref": "scene:entry",
            "predicate": "acoustic_event",
            "value": "window_opening",
        }]
    )
    held = build_deliberative_plan(
        make_task(), [unsupported], world_state=world, **plan_kwargs()
    )
    assert held["plan_state"] == "HELD"
    assert held["options"][0]["world_condition_checks"][0]["status"] == "NOT_SUPPORTED"
    assert (
        "world_condition_not_supported:scene:entry:acoustic_event:window_opening"
        in held["options"][0]["blockers"]
    )

    missing_world = build_deliberative_plan(
        make_task(), [conditional], **plan_kwargs()
    )
    assert (
        missing_world["options"][0]["world_condition_checks"][0]["status"]
        == "NOT_EVALUATED_NO_WORLD_STATE"
    )
    assert (
        "world_state_required_for_option_conditions"
        in missing_world["options"][0]["blockers"]
    )


def test_plan_holds_world_condition_with_unresolved_conflict():
    observations = [
        observation(
            "obs-occ-1", "audio", "sensor-a", "scene:room",
            "occupancy", "occupied", 0.8, "media:audio:1",
        ),
        observation(
            "obs-occ-2", "video", "sensor-b", "scene:room",
            "occupancy", "empty", 0.8, "media:video:1",
        ),
    ]
    fusion = fuse_multimodal_perception_evidence(observations, evaluated_at=EVAL)
    world = build_cognitive_world_state(fusion, generated_at=EVAL)
    assert world["conflicts"][0]["status"] == "UNRESOLVED_CONFLICT"
    conditional = make_option(
        required_world_conditions=[{
            "subject_ref": "scene:room",
            "predicate": "occupancy",
            "value": "occupied",
        }]
    )
    result = build_deliberative_plan(
        make_task(), [conditional], world_state=world, **plan_kwargs()
    )
    assert result["plan_state"] == "HELD"
    check = result["options"][0]["world_condition_checks"][0]
    assert check["status"] == "DISPUTED"
    assert (
        "world_condition_disputed:scene:room:occupancy"
        in result["options"][0]["blockers"]
    )
    assert (
        "resolve_world_conflict_with_discriminating_evidence"
        in result["next_evidence_steps"]
    )
    assert "world_state_has_unresolved_conflicts" in result["unknowns"]


def test_plan_rejects_cyclic_unknown_and_duplicate_step_dependencies():
    cyclic = make_option(steps=[
        {"step_id": "s1", "description": "first", "depends_on": ["s2"]},
        {"step_id": "s2", "description": "second", "depends_on": ["s1"]},
    ])
    with pytest.raises(ValueError, match="step_dependency_cycle"):
        build_deliberative_plan(make_task(), [cyclic], **plan_kwargs())

    unknown = make_option(steps=[
        {"step_id": "s1", "description": "first", "depends_on": ["s9"]},
    ])
    with pytest.raises(ValueError, match="unknown_step_dependency"):
        build_deliberative_plan(make_task(), [unknown], **plan_kwargs())

    with pytest.raises(ValueError, match="duplicate_option_id"):
        build_deliberative_plan(
            make_task(), [make_option(), make_option()], **plan_kwargs()
        )

    duplicate_steps = make_option(steps=[
        {"step_id": "s1", "description": "first"},
        {"step_id": "s1", "description": "second"},
    ])
    with pytest.raises(ValueError, match="duplicate_step_id"):
        build_deliberative_plan(make_task(), [duplicate_steps], **plan_kwargs())


def test_plan_requires_resolved_requested_specialists_and_marks_caller_supplied():
    task = make_task(specialist_disciplines=["acoustic analysis"])
    option = make_option()
    held = build_deliberative_plan(
        task, [option], granted_capabilities=["evidence.read"], evaluated_at=EVAL
    )
    assert held["plan_state"] == "HELD"
    blockers = held["options"][0]["blockers"]
    assert "specialist_not_resolved:acoustic analysis" in blockers
    assert "requested_specialist_not_resolved:acoustic analysis" in blockers
    assert (
        held["requested_specialist_resolution"]["acoustic analysis"]["status"]
        == "NOT_RESOLVED"
    )
    assert (
        held["options"][0]["steps"][0]["specialist_resolution"]["status"]
        == "NOT_RESOLVED"
    )

    resolved = build_deliberative_plan(task, [option], **plan_kwargs())
    assert resolved["plan_state"] == "READY_FOR_INDEPENDENT_REVIEW"
    resolution = resolved["options"][0]["steps"][0]["specialist_resolution"]
    assert resolution["status"] == "RESOLVED_CALLER_SUPPLIED"
    assert resolution["owner"] == "skillforge:acoustic-analysis"
    assert resolution["evidence_ref"] == "registry:skillforge:acoustic-analysis:v1"
    assert resolution["authenticated"] is False
    assert resolved["specialist_availability_authenticated"] is False

    unassigned = make_option(steps=[{
        "step_id": "s1",
        "description": "Review evidence without the requested specialist.",
        "depends_on": [],
        "required_capabilities": ["evidence.read"],
        "evidence_refs": ["media:audio:1"],
        "produces": ["assessment report"],
    }])
    unassigned_result = build_deliberative_plan(
        task, [unassigned], **plan_kwargs()
    )
    assert (
        "requested_specialist_not_assigned:acoustic analysis"
        in unassigned_result["options"][0]["blockers"]
    )


def test_plan_blocks_guarded_execute_capability_without_grant_and_approval():
    task = make_task()
    guarded = make_option(
        option_id="opt-send",
        required_authority_mode="GUARDED_EXECUTE",
        side_effect_class="external_communication",
        required_capabilities=["outreach.send"],
        steps=[{
            "step_id": "s1",
            "description": "Send the approved external notification.",
            "depends_on": [],
            "required_capabilities": ["outreach.send"],
            "side_effect_class": "external_communication",
            "produces": ["assessment report"],
        }],
    )
    held = build_deliberative_plan(
        task, [guarded], granted_capabilities=["evidence.read"], evaluated_at=EVAL
    )
    blockers = held["options"][0]["blockers"]
    assert held["plan_state"] == "HELD"
    assert "authority_mode_insufficient:GUARDED_EXECUTE" in blockers
    assert "side_effect_requires_guarded_execute:external_communication" in blockers
    assert "capability_not_permitted:outreach.send:capability_not_granted" in blockers
    assert "capability_not_permitted:outreach.send:approval_required" in blockers

    permitted = build_deliberative_plan(
        task,
        [guarded],
        granted_capabilities=["outreach.send"],
        authority_mode="GUARDED_EXECUTE",
        approval_present=True,
        evaluated_at=EVAL,
    )
    assert permitted["plan_state"] == "READY_FOR_INDEPENDENT_REVIEW"
    assert permitted["verification_requirements"]["human_approval_required"] is True
    assert permitted["execution_ready"] is False
    assert permitted["execution_authority"] == "none"
    assert permitted["execution_performed"] is False
    assert permitted["capability_inputs"]["caller_supplied_not_authenticated"] is True


def test_plan_holds_options_missing_assumptions_stop_conditions_criteria_or_artifacts():
    incomplete = make_option(
        option_id="opt-incomplete",
        assumptions=[],
        stop_conditions=[],
        addresses_criteria=["corroborated event assessment"],
        produces=[],
        steps=[{
            "step_id": "s1",
            "description": "Draft a report without mapped artifacts.",
            "depends_on": [],
            "required_capabilities": ["evidence.read"],
            "evidence_refs": ["media:audio:1"],
            "produces": [],
        }],
    )
    result = build_deliberative_plan(make_task(), [incomplete], **plan_kwargs())
    blockers = result["options"][0]["blockers"]
    assert "assumptions_required" in blockers
    assert "stop_conditions_required" in blockers
    assert "acceptance_criteria_not_addressed:safe next step" in blockers
    assert "requested_artifact_not_addressed:assessment report" in blockers
    assert result["plan_state"] == "HELD"

    side_effect = make_option(
        option_id="opt-side-effect",
        side_effect_class="external_communication",
    )
    side_effect_result = build_deliberative_plan(
        make_task(), [side_effect], **plan_kwargs()
    )
    assert (
        "side_effect_requires_guarded_execute:external_communication"
        in side_effect_result["options"][0]["blockers"]
    )


def test_plan_rejects_invalid_task_world_and_option_contracts():
    task = make_task()
    bad_task = dict(task)
    bad_task["schema_version"] = "wrong"
    with pytest.raises(ValueError, match="task_packet_schema_mismatch"):
        build_deliberative_plan(bad_task, [make_option()], **plan_kwargs())

    bad_task = dict(task)
    bad_task["execution_authority"] = "execute"
    with pytest.raises(ValueError, match="task_packet_authority_contract_invalid"):
        build_deliberative_plan(bad_task, [make_option()], **plan_kwargs())

    bad_world = {
        "schema_version": "athena.cognitive_world_state.v1",
        "state": "EVIDENCE_PRESENT",
        "entities": [],
        "conflicts": [],
        "execution_authority": "execute",
        "persistence_performed": False,
    }
    with pytest.raises(ValueError, match="world_state_authority_invalid"):
        build_deliberative_plan(
            task, [make_option()], world_state=bad_world, **plan_kwargs()
        )

    with pytest.raises(ValueError, match="options_required"):
        build_deliberative_plan(task, [], **plan_kwargs())

    with pytest.raises(ValueError, match="unsupported_authority_mode"):
        build_deliberative_plan(
            task, [make_option()], **plan_kwargs(authority_mode="ROOT")
        )

    with pytest.raises(ValueError, match="addresses_criteria_not_in_task"):
        build_deliberative_plan(
            task,
            [make_option(addresses_criteria=["not a task criterion"])],
            **plan_kwargs(),
        )


def test_plan_ranking_is_deterministic_and_unknown_risk_ranks_after_known_risk():
    known = make_option(option_id="opt-known-risk", risk_score=0.9)
    unknown = make_option(option_id="opt-unknown-risk", risk_score=None)
    first = build_deliberative_plan(make_task(), [unknown, known], **plan_kwargs())
    second = build_deliberative_plan(make_task(), [known, unknown], **plan_kwargs())
    assert first == second
    assert first["eligible_option_ids"] == ["opt-known-risk", "opt-unknown-risk"]
    assert first["selected_option_id"] == "opt-known-risk"


def test_cognitive_cycle_runs_headless_fusion_world_state_plan_pipeline():
    task = make_task(specialist_disciplines=["acoustic analysis"])
    options = [make_option(
        required_world_conditions=[{
            "subject_ref": "scene:entry",
            "predicate": "acoustic_event",
            "value": "glass_breaking",
            "min_support_score": 0.8,
            "min_independent_source_count": 2,
        }]
    )]
    observations = [
        observation(
            "obs-audio-1", "audio", "moss-audio", "scene:entry",
            "acoustic_event", "glass_breaking", 0.9, "media:audio:1",
        ),
        observation(
            "obs-video-1", "video", "vision-event", "scene:entry",
            "acoustic_event", "glass_breaking", 0.85, "media:video:1",
        ),
    ]
    result = run_cognitive_cycle_preview(
        task, options, observations=observations, **plan_kwargs()
    )
    assert result["schema_version"] == "athena.cognitive_cycle.v1"
    stage_names = [row["stage"] for row in result["pipeline_stages"]]
    assert stage_names[0] == "task_intake_validation"
    assert "deliberative_planning" in stage_names
    assert result["fusion_trace"]["belief_count"] == 1
    assert result["fusion_trace"]["evidence_count"] == 2
    assert result["plan"]["plan_state"] == "READY_FOR_INDEPENDENT_REVIEW"
    check = result["plan"]["selected_plan"]["world_condition_checks"][0]
    assert check["status"] == "SUPPORTED_HYPOTHESIS"
    assert check["claim_is_verified_truth"] is False
    assert result["world_state_trace"]["state"] == "EVIDENCE_PRESENT"
    assert result["plan"]["selected_plan"]["steps"][0]["specialist_resolution"][
        "status"
    ] == "RESOLVED_CALLER_SUPPLIED"
    assert result["memory_query"]["task_id"] == "athena-plan-1"
    assert result["headless"] is True
    assert result["execution_ready"] is False
    assert result["execution_authority"] == "none"
    assert result["execution_performed"] is False
    assert result["model_inference_performed"] is False
    assert result["raw_media_persisted"] is False
    assert result["private_chain_of_thought_persisted"] is False


def test_cognitive_cycle_rejects_ambiguous_inputs_and_over_authorised_fusion():
    task = make_task()
    options = [make_option()]
    observations = [
        observation(
            "obs-1", "audio", "moss-audio", "scene:entry",
            "acoustic_event", "glass_breaking", 0.9, "media:audio:1",
        )
    ]
    with pytest.raises(ValueError, match="ambiguous_fusion_inputs"):
        run_cognitive_cycle_preview(
            task, options, observations=observations, fusion_result={},
            **plan_kwargs(),
        )
    with pytest.raises(ValueError, match="ambiguous_world_state_inputs"):
        run_cognitive_cycle_preview(
            task, options, observations=observations, world_state={},
            **plan_kwargs(),
        )
    bad_fusion = {
        "schema_version": "athena.cognitive_fusion.v1",
        "evaluated_at": EVAL,
        "beliefs": [],
        "conflicts": [],
        "risk_assessments": [],
        "requested_observations": [],
        "execution_authority": "execute",
        "external_actions_performed": False,
    }
    with pytest.raises(ValueError, match="fusion_execution_authority_not_none"):
        run_cognitive_cycle_preview(
            task, options, fusion_result=bad_fusion, **plan_kwargs()
        )


def _api_client():
    app = FastAPI()
    app.include_router(create_agi_control_router())
    return TestClient(app)


def _api_task_packet():
    return build_frontier_task_packet(
        task_id="api-plan-1",
        objective="Assess supplied evidence and produce a bounded report.",
        problem_statement="Create a safe next-step plan from supplied evidence.",
        task_mode="analysis",
        problem_source="mixed",
        evidence_refs=["evidence:brief:1"],
        data_refs=["media:audio:1"],
        acceptance_criteria=["grounded assessment"],
        requested_artifacts=["assessment report"],
        input_modalities=["text", "audio"],
        output_modalities=["text"],
    )


def _api_option():
    return {
        "option_id": "opt-review",
        "summary": "Review grounded evidence and draft the report.",
        "reversible": True,
        "risk_score": 0.2,
        "required_capabilities": ["evidence.read"],
        "assumptions": ["supplied evidence is authentic for preview"],
        "stop_conditions": ["stop if evidence is missing"],
        "evidence_refs": ["evidence:brief:1", "media:audio:1"],
        "addresses_criteria": ["grounded assessment"],
        "produces": ["assessment report"],
        "steps": [{
            "step_id": "s1",
            "description": "Review evidence and draft the report.",
            "depends_on": [],
            "required_capabilities": ["evidence.read"],
            "evidence_refs": ["media:audio:1"],
            "produces": ["assessment report"],
        }],
    }


def test_plan_preview_api_is_auditable_non_executing_and_fails_closed():
    response = _api_client().post(
        "/v1/agi-control/plan/preview",
        json={
            "task_packet": _api_task_packet(),
            "options": [_api_option()],
            "granted_capabilities": ["evidence.read"],
            "evaluated_at": EVAL,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["schema_version"] == "athena.deliberative_plan.v1"
    assert body["selected_option_id"] == "opt-review"
    assert body["plan_state"] == "READY_FOR_INDEPENDENT_REVIEW"
    assert body["execution_authority"] == "none"
    assert body["execution_ready"] is False
    assert body["execution_performed"] is False
    assert body["tasks_scheduled"] is False
    assert body["private_chain_of_thought_persisted"] is False
    assert body["memory_query"]["task_type"] == "planning"

    bad = _api_client().post(
        "/v1/agi-control/plan/preview",
        json={"task_packet": {"schema_version": "wrong"}, "options": [_api_option()]},
    )
    assert bad.status_code == 422
    assert bad.json()["detail"] == "task_packet_schema_mismatch"


def test_cognitive_cycle_preview_api_runs_headless_pipeline_without_execution():
    response = _api_client().post(
        "/v1/agi-control/cognitive-cycle/preview",
        json={
            "task_packet": _api_task_packet(),
            "options": [_api_option()],
            "observations": [observation(
                "api-obs-1", "audio", "moss-audio", "scene:entry",
                "acoustic_event", "glass_breaking", 0.9, "media:audio:1",
            )],
            "granted_capabilities": ["evidence.read"],
            "evaluated_at": EVAL,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["schema_version"] == "athena.cognitive_cycle.v1"
    assert body["headless"] is True
    assert body["fusion_trace"]["belief_count"] == 1
    assert body["world_state_trace"]["state"] == "EVIDENCE_PRESENT"
    assert body["plan"]["plan_state"] == "READY_FOR_INDEPENDENT_REVIEW"
    assert body["plan"]["selected_option_id"] == "opt-review"
    assert body["execution_authority"] == "none"
    assert body["execution_performed"] is False
    assert body["tasks_scheduled"] is False
    assert body["persistence_performed"] is False
    assert body["raw_media_persisted"] is False
