from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from empire_os.agi_control_api import create_agi_control_router
from empire_os.agi_control_plane import build_frontier_task_packet
from empire_os.cognitive_engine import run_cognitive_engine


EVAL = "2026-12-28T12:00:00Z"
EVAL_DT = datetime(2026, 12, 28, 12, 0, tzinfo=timezone.utc)
TASK_KEY = "task_" + "a" * 24


def make_task(**overrides):
    kwargs = {
        "task_id": "athena-engine-1",
        "objective": "Assess supplied evidence and plan a bounded report.",
        "problem_statement": "Create a safe next-step plan from supplied evidence.",
        "task_mode": "analysis",
        "problem_source": "mixed",
        "domain_hints": ["verification", "acoustics"],
        "evidence_refs": ["evidence:brief:1"],
        "data_refs": ["media:audio:1"],
        "sensory_evidence_refs": ["media:audio:1"],
        "constraints": ["no external escalation"],
        "acceptance_criteria": ["grounded assessment"],
        "requested_artifacts": ["assessment report"],
        "input_modalities": ["text", "audio"],
        "output_modalities": ["text"],
    }
    kwargs.update(overrides)
    return build_frontier_task_packet(**kwargs)


def make_option(
    option_id="opt-review", *, include_specialists=True,
    verification_target=None, **overrides,
):
    s1 = {
        "step_id": "s1",
        "description": "Review supplied evidence.",
        "depends_on": [],
        "required_capabilities": ["evidence.read"],
        "evidence_refs": ["media:audio:1"],
        "produces": [],
        "side_effect_class": "none",
    }
    s2 = {
        "step_id": "s2",
        "description": "Prepare the assessment report.",
        "depends_on": ["s1"],
        "required_capabilities": ["evidence.read"],
        "evidence_refs": ["evidence:brief:1"],
        "produces": ["assessment report"],
        "side_effect_class": "none",
    }
    s3 = {
        "step_id": "s3",
        "description": "Check the assessment against constraints.",
        "depends_on": ["s1"],
        "required_capabilities": ["evidence.read"],
        "evidence_refs": ["evidence:brief:1"],
        "produces": [],
        "side_effect_class": "none",
    }
    if include_specialists:
        s2["specialist_discipline"] = "worker:swarm_v6"
        s3["specialist_discipline"] = "worker:swarm_v6"
    if verification_target is not None:
        s2["verification_target"] = verification_target
    base = {
        "option_id": option_id,
        "summary": "Review grounded evidence and prepare an assessment report.",
        "rationale": "Uses only grounded evidence in reversible internal steps.",
        "reversible": True,
        "risk_score": 0.2,
        "expected_value_cents": 1000,
        "expected_cost_cents": 100,
        "required_authority_mode": "OBSERVE",
        "side_effect_class": "none",
        "required_capabilities": ["evidence.read"],
        "assumptions": ["supplied evidence is authentic for preview purposes"],
        "stop_conditions": ["stop if evidence is missing or conflicting"],
        "evidence_refs": ["evidence:brief:1", "media:audio:1"],
        "addresses_criteria": ["grounded assessment"],
        "produces": ["assessment report"],
        "required_world_conditions": [],
        "steps": [s1, s2, s3],
    }
    base.update(overrides)
    return base


def make_options(*, include_specialists=False, verification_target=None):
    return [
        make_option(
            include_specialists=include_specialists,
            verification_target=verification_target,
        ),
        make_option(
            "opt-alt",
            include_specialists=include_specialists,
            risk_score=0.4,
            expected_value_cents=900,
            expected_cost_cents=200,
        ),
    ]


def observation():
    return {
        "observation_id": "obs:engine:1",
        "modality": "text",
        "source_id": "brief:1",
        "subject_ref": "asset:alpha",
        "predicate": "status",
        "value": "nominal",
        "confidence": 0.8,
        "observed_at": EVAL,
        "evidence_ref": "evidence:brief:1",
    }


def verification_snapshot(*, job_age_seconds=0):
    job_id = "coder_job_" + "c" * 32
    report_hash = "d" * 64
    summary = {
        "schema_version": "empire.coder-verification-summary.v1",
        "job_id": job_id,
        "job_status": "COMPLETED",
        "job_updated_at": (
            EVAL_DT - timedelta(seconds=job_age_seconds)
        ).isoformat(),
        "verdict": "PASS",
        "check_count": 3,
        "passed_check_count": 3,
        "failed_check_names": [],
        "warning_count": 0,
        "verification_commands_present": True,
        "substantive_validation_present": True,
        "tests": ["tests/test_sample.py"],
        "report_sha256": report_hash,
        "evidence_ref": f"coder_job:{job_id}:verification:{report_hash}",
        "record_authenticity_verified": False,
        "production_outcome_verified": False,
        "execution_authority": "none",
    }
    return {
        "schema_version": "empire.completion-task-monitor.v1",
        "status": "AVAILABLE",
        "mode": "OBSERVE",
        "generated_at": EVAL_DT.isoformat(),
        "source_age_seconds": 0,
        "execution_authority": "none",
        "monitoring_not_dispatch": True,
        "automatic_checklist_mutation_allowed": False,
        "external_execution_performed": False,
        "checklist": {
            "checked_done_is_not_independent_production_proof": True,
        },
        "items": [{
            "task_key": TASK_KEY,
            "item_id": "check_" + "e" * 16,
            "state": "NEEDS_LIVE_PROOF",
            "verification_job_id": job_id,
            "verification_result_summary": summary,
        }],
    }


def test_engine_stops_at_options_and_resumes_with_lineage():
    first = run_cognitive_engine(task_packet=make_task(), evaluated_at=EVAL)
    assert first["schema_version"] == "athena.cognitive_run.v1"
    assert first["status"] == "AWAITING_INPUT"
    assert first["run_revision"] == 1
    assert first["parent_run_id"] is None
    assert first["run_lineage"] == [first["run_id"]]
    assert first["run_id"].startswith("athena-run:")
    stages = {row["stage"]: row["status"] for row in first["stages"]}
    assert stages["intake"] == "COMPLETED"
    assert stages["option_deliberation"] == "AWAITING_INPUT"
    assert stages["decision"] == "NOT_PERFORMED"
    assert first["next_required_inputs"][0]["input"] == "options"
    assert first["plan"] is None
    assert first["decision"] is None
    assert first["attention_required"][0]["code"] == "missing_candidate_options"
    assert first["execution_authority"] == "none"
    assert first["execution_ready"] is False
    assert first["continuation_state"]["task_packet"]["task_id"] == (
        "athena-engine-1"
    )

    second = run_cognitive_engine(
        options=make_options(),
        granted_capabilities=["evidence.read"],
        previous_run_state=first,
        evaluated_at=EVAL,
    )
    assert second["run_revision"] == 2
    assert second["parent_run_id"] == first["run_id"]
    assert second["run_lineage"] == [first["run_id"], second["run_id"]]
    assert second["run_id"] != first["run_id"]
    assert second["task_packet"]["task_id"] == "athena-engine-1"
    assert second["status"] == "AWAITING_INDEPENDENT_VERIFICATION"
    assert second["plan"]["plan_state"] == "READY_FOR_INDEPENDENT_REVIEW"
    assert second["decision"]["decision_state"] == (
        "AWAITING_INDEPENDENT_VERIFICATION"
    )
    assert second["next_required_inputs"][0]["input"] == "bound_verification_target"
    stage2 = {row["stage"]: row["status"] for row in second["stages"]}
    assert stage2["planning"] == "READY_FOR_INDEPENDENT_REVIEW"
    assert stage2["option_deliberation"] == "COMPLETED"
    history = second["run_history"]
    assert any(
        row["revision"] == 1 and row["stage"] == "option_deliberation"
        and row["status"] == "AWAITING_INPUT"
        for row in history
    )

    tampered = dict(second)
    tampered["execution_ready"] = True
    with pytest.raises(ValueError, match="previous_run_state_authority_invalid"):
        run_cognitive_engine(previous_run_state=tampered, evaluated_at=EVAL)
    mismatched = dict(second)
    mismatched["run_lineage"] = [first["run_id"], "athena-run:" + "0" * 32]
    with pytest.raises(ValueError, match="previous_run_state_lineage_invalid"):
        run_cognitive_engine(previous_run_state=mismatched, evaluated_at=EVAL)
    with pytest.raises(ValueError, match="previous_run_state_task_mismatch"):
        run_cognitive_engine(
            task_packet=make_task(task_id="athena-engine-other"),
            previous_run_state=second,
            evaluated_at=EVAL,
        )


def test_engine_runs_full_lifecycle_with_waves_and_owner_evidence():
    snapshot = verification_snapshot()
    record = run_cognitive_engine(
        task_packet=make_task(),
        options=make_options(verification_target={
            "kind": "completion_task", "task_key": TASK_KEY,
        }),
        observations=[observation()],
        granted_capabilities=["evidence.read"],
        specialist_source="owners",
        memory_source="owners",
        memory_tenant_id="tenant-alpha",
        verification_evidence_source="owners",
        completion_snapshot=snapshot,
        evaluated_at=EVAL,
    )
    assert record["status"] == "PENDING_APPROVAL_REVIEW"
    stages = {row["stage"]: row["status"] for row in record["stages"]}
    assert stages["perception_fusion"] == "COMPLETED"
    assert stages["world_state_projection"] == "SUPPLIED"
    assert stages["memory_retrieval"] == "COMPLETED"
    assert stages["option_deliberation"] == "COMPLETED"
    assert stages["planning"] == "READY_FOR_INDEPENDENT_REVIEW"
    assert stages["specialist_allocation"] == (
        "STRUCTURALLY_ALLOCATED_NOT_DISPATCHED"
    )
    assert stages["independent_verification"] == "EVIDENCE_RECORDED"
    assert stages["decision"] == (
        "INDEPENDENT_EVIDENCE_RECORDED_PENDING_APPROVAL"
    )
    assert stages["approval_gate"] == "REQUIRED_NOT_GRANTED"
    assert stages["experience_record"] == "NOT_RECORDED"

    assert record["world_state"]["state"] == "EVIDENCE_PRESENT"
    assert record["world_state_trace"]["execution_authority"] == "none"
    assert record["plan"]["memory_tenant_id"] == "tenant-alpha"
    assert record["memory_retrieval"]["tenant_id"] == "tenant-alpha"
    assert record["memory_retrieval"]["tenant_filter_applied"] is True
    assert record["decision"]["verification_evidence_source"] == "owners"
    assert record["decision"]["approval_gate"]["state"] == (
        "REQUIRED_NOT_GRANTED"
    )
    assert record["decision"]["execution_ready"] is False

    allocation = record["specialist_allocation"]
    assert allocation["assignment_count"] == 3
    assert allocation["wave_count"] == 2
    assert allocation["assigned_owner_record_count"] == 0
    assert allocation["unresolved_specialist_count"] == 0
    assert allocation["no_specialist_count"] == 3
    assert allocation["authenticated_agent_count"] == 0
    assert allocation["dispatch_performed"] is False
    assert allocation["specialist_availability_authenticated"] is False
    assert allocation["reliability_history_connected"] is False
    waves = {wave["wave"]: wave for wave in allocation["waves"]}
    assert waves[1]["step_ids"] == ["s1"]
    assert waves[2]["step_ids"] == ["s2", "s3"]
    assert waves[2]["parallel_structurally_compatible"] is True
    assert waves[2]["parallel_preview_only"] is True
    assignments = {
        row["step_id"]: row for row in allocation["assignments"]
    }
    assert assignments["s1"]["assignment_status"] == "NO_SPECIALIST_DECLARED"
    assert assignments["s2"]["assignment_status"] == "NO_SPECIALIST_DECLARED"
    assert assignments["s2"]["wave"] == 2
    assert assignments["s2"]["depends_on"] == ["s1"]
    assert assignments["s2"]["dispatched"] is False
    assert assignments["s2"]["execution_authority"] == "none"

    assert record["owner_verification_evidence"]["collected_count"] == 1
    assert record["experience_record"]["status"] == "NOT_RECORDED"
    assert record["experience_record"]["durable_memory_write_performed"] is False
    boundaries = record["capability_boundaries"]
    assert boundaries["authenticated_worker_identity_connected"] is False
    assert boundaries["warden_governor_capability_grant_connected"] is False
    assert boundaries["owner_collected_verification_connected"] is True
    assert boundaries["approval_gate_status"] == "REQUIRED_NOT_GRANTED"
    assert boundaries["execution_authority"] == "none"
    for flag in (
        "execution_ready", "execution_performed", "tasks_dispatched",
        "tasks_scheduled", "memory_write_performed", "persistence_performed",
        "external_actions_performed", "model_inference_performed",
        "raw_media_persisted", "private_chain_of_thought_persisted",
        "specialist_availability_authenticated",
        "evidence_authenticity_verified", "approval_granted",
        "policy_mutation", "permission_expansion",
        "production_promotion_allowed",
    ):
        assert record[flag] is False, flag
    codes = {row["code"] for row in record["attention_required"]}
    assert "approval_gate_required_not_granted" in codes
    quality = record["reasoning_quality"]
    assert quality["dimensions"]["verification_and_governance"]["score"] >= 0.95
    assert "strengthen_verification_and_approval_provenance" not in (
        quality["improvement_actions"]
    )
    assert quality["affects_decision_or_gates"] is False
    assert quality["execution_authority"] == "none"
    assert "cognitive_engine.run_cognitive_engine" not in (
        record["capabilities_used"]
    )
    assert "cognitive_planner.build_deliberative_plan" in (
        record["capabilities_used"]
    )
    assert "cognitive_decision.collect_owner_verification_evidence" in (
        record["capabilities_used"]
    )


def test_engine_allocates_owner_specialists_without_claiming_authentication():
    record = run_cognitive_engine(
        task_packet=make_task(),
        options=make_options(include_specialists=True),
        granted_capabilities=["evidence.read"],
        specialist_source="owners",
        evaluated_at=EVAL,
    )
    assert record["plan"]["plan_state"] == "READY_FOR_INDEPENDENT_REVIEW"
    assert record["status"] == "RETURN_FOR_CORRECTION"
    assert record["decision"]["decision_state"] == "RETURN_FOR_CORRECTION"
    assert any(
        blocker in {
            "metacognitive_review:acceptance_criteria_not_addressed",
            "missing_plan_criterion:specialist_availability_authenticated",
        }
        for blocker in record["decision"]["blockers"]
    )
    allocation = record["specialist_allocation"]
    assert allocation["assignment_count"] == 3
    assert allocation["assigned_owner_record_count"] == 2
    assert allocation["unresolved_specialist_count"] == 0
    assert allocation["no_specialist_count"] == 1
    assert allocation["authenticated_agent_count"] == 0
    assert allocation["specialist_availability_authenticated"] is False
    assignments = {row["step_id"]: row for row in allocation["assignments"]}
    assert assignments["s2"]["assignment_status"] == (
        "ASSIGNED_OWNER_RECORD_AGENT_NOT_AUTHENTICATED"
    )
    assert assignments["s2"]["specialist_resolution"][
        "owner_record_verified"
    ] is True
    assert assignments["s2"]["specialist_resolution"][
        "agent_identity_authenticated"
    ] is False
    assert assignments["s2"]["dispatched"] is False
    assert assignments["s2"]["execution_authority"] == "none"
    codes = {row["code"] for row in record["attention_required"]}
    assert "specialist_identity_unauthenticated" in codes
    assert record["execution_authority"] == "none"
    assert record["tasks_dispatched"] is False


def test_engine_fails_closed_for_stale_evidence_and_ambiguous_inputs():
    snapshot = verification_snapshot(job_age_seconds=1800)
    stale = run_cognitive_engine(
        task_packet=make_task(),
        options=make_options(verification_target={
            "kind": "completion_task", "task_key": TASK_KEY,
        }),
        granted_capabilities=["evidence.read"],
        specialist_source="owners",
        verification_evidence_source="owners",
        completion_snapshot=snapshot,
        evaluated_at=EVAL,
    )
    assert stale["status"] == "RETURN_FOR_CORRECTION"
    assert stale["decision"]["decision_state"] == "RETURN_FOR_CORRECTION"
    assert stale["next_required_inputs"][0]["input"] == (
        "revised_plan_or_verified_evidence"
    )
    codes = [row["code"] for row in stale["attention_required"]]
    assert "independent_verification_failed_or_held" in codes
    assert "decision_return_for_correction" in codes
    assert stale["execution_authority"] == "none"

    no_snapshot = run_cognitive_engine(
        task_packet=make_task(),
        options=make_options(verification_target={
            "kind": "completion_task", "task_key": TASK_KEY,
        }),
        granted_capabilities=["evidence.read"],
        specialist_source="owners",
        verification_evidence_source="owners",
        evaluated_at=EVAL,
    )
    assert no_snapshot["status"] == "AWAITING_INDEPENDENT_VERIFICATION"
    assert no_snapshot["next_required_inputs"][0]["input"] == (
        "fresh_verified_owner_evidence"
    )
    assert no_snapshot["owner_verification_evidence"]["targets"][0][
        "reason"
    ] == "completion_monitor_snapshot_unavailable"

    with pytest.raises(ValueError, match="ambiguous_verification_evidence_sources"):
        run_cognitive_engine(
            task_packet=make_task(),
            options=make_options(),
            verification_evidence_source="owners",
            verification_evidence=[{"schema_version": "unused"}],
            completion_snapshot=verification_snapshot(),
            evaluated_at=EVAL,
        )
    with pytest.raises(ValueError, match="ambiguous_verification_evidence_sources"):
        run_cognitive_engine(
            task_packet=make_task(),
            options=make_options(),
            verification_evidence_source="caller_supplied",
            completion_snapshot=verification_snapshot(),
            evaluated_at=EVAL,
        )
    with pytest.raises(ValueError, match="ambiguous_task_intake"):
        run_cognitive_engine(
            task_packet=make_task(),
            objective_input={
                "task_id": "athena-engine-1",
                "objective": "x",
                "problem_statement": "y",
                "task_mode": "analysis",
                "problem_source": "from_scratch",
            },
            evaluated_at=EVAL,
        )
    with pytest.raises(ValueError, match="ambiguous_fusion_inputs"):
        run_cognitive_engine(
            task_packet=make_task(),
            options=make_options(),
            observations=[observation()],
            fusion_result={"schema_version": "athena.cognitive_fusion.v1"},
            evaluated_at=EVAL,
        )
    with pytest.raises(ValueError, match="ambiguous_world_state_inputs"):
        run_cognitive_engine(
            task_packet=make_task(),
            options=make_options(),
            observations=[observation()],
            world_state={"schema_version": "athena.cognitive_world_state.v1"},
            evaluated_at=EVAL,
        )
    with pytest.raises(ValueError, match="objective_input_unknown_fields"):
        run_cognitive_engine(
            objective_input={"unexpected": "value"},
            evaluated_at=EVAL,
        )

    from_objective = run_cognitive_engine(
        objective_input={
            "task_id": "athena-engine-objective",
            "objective": "Assess supplied evidence.",
            "problem_statement": "Decide the next safe step.",
            "task_mode": "analysis",
            "problem_source": "from_scratch",
            "acceptance_criteria": ["grounded assessment"],
        },
        evaluated_at=EVAL,
    )
    assert from_objective["status"] == "AWAITING_INPUT"
    assert from_objective["task_packet"]["task_id"] == "athena-engine-objective"
    assert "agi_control_plane.build_frontier_task_packet" in (
        from_objective["capabilities_used"]
    )


def _api_client(*, provider="snapshot", authorizer=True, snapshot=None):
    app = FastAPI()
    kwargs = {}
    if provider == "snapshot":
        kwargs["completion_monitor_provider"] = lambda: snapshot
    elif provider == "none":
        kwargs["completion_monitor_provider"] = lambda: None
    if authorizer is not None:
        kwargs["task_evidence_authorizer"] = lambda _request: authorizer
    app.include_router(create_agi_control_router(**kwargs))
    return TestClient(app)


def test_engine_api_runs_and_continues_and_gates_owner_evidence():
    task = make_task()
    first = _api_client().post(
        "/v1/agi-control/cognitive-run/preview",
        json={"task_packet": task, "evaluated_at": EVAL},
    )
    assert first.status_code == 200
    first_body = first.json()
    assert first_body["status"] == "AWAITING_INPUT"
    assert first_body["execution_authority"] == "none"

    continued = _api_client().post(
        "/v1/agi-control/cognitive-run/preview",
        json={
            "previous_run_state": first_body,
            "options": make_options(),
            "granted_capabilities": ["evidence.read"],
            "memory_tenant_id": "tenant-alpha",
            "evaluated_at": EVAL,
        },
    )
    assert continued.status_code == 200
    continued_body = continued.json()
    assert continued_body["run_revision"] == 2
    assert continued_body["parent_run_id"] == first_body["run_id"]
    assert continued_body["plan"]["plan_state"] == "READY_FOR_INDEPENDENT_REVIEW"
    assert continued_body["decision"] is not None
    assert continued_body["execution_ready"] is False

    payload = {
        "task_packet": task,
        "options": make_options(verification_target={
            "kind": "completion_task", "task_key": TASK_KEY,
        }),
        "granted_capabilities": ["evidence.read"],
        "specialist_source": "owners",
        "verification_evidence_source": "owners",
        "evaluated_at": EVAL,
    }
    snapshot = verification_snapshot()
    denied = _api_client(
        provider="snapshot", authorizer=None, snapshot=snapshot
    ).post("/v1/agi-control/cognitive-run/preview", json=payload)
    assert denied.status_code == 503
    assert denied.json()["detail"] == (
        "athena_task_evidence_authorization_not_configured"
    )
    forbidden = _api_client(
        provider="snapshot", authorizer=False, snapshot=snapshot
    ).post("/v1/agi-control/cognitive-run/preview", json=payload)
    assert forbidden.status_code == 403
    assert forbidden.json()["detail"] == (
        "athena_task_evidence_authorization_denied"
    )
    no_snapshot = _api_client(
        provider="none", authorizer=True, snapshot=snapshot
    ).post("/v1/agi-control/cognitive-run/preview", json=payload)
    assert no_snapshot.status_code == 503
    assert no_snapshot.json()["detail"] == (
        "athena_completion_monitor_snapshot_unavailable"
    )
    ambiguous = _api_client(
        provider="snapshot", authorizer=True, snapshot=snapshot
    ).post(
        "/v1/agi-control/cognitive-run/preview",
        json={**payload, "verification_evidence": [{"schema_version": "unused"}]},
    )
    assert ambiguous.status_code == 422
    assert ambiguous.json()["detail"] == (
        "ambiguous_verification_evidence_sources"
    )

    ok = _api_client(
        provider="snapshot", authorizer=True, snapshot=snapshot
    ).post("/v1/agi-control/cognitive-run/preview", json=payload)
    assert ok.status_code == 200
    body = ok.json()
    assert body["status"] == "PENDING_APPROVAL_REVIEW"
    assert body["decision"]["verification_evidence_source"] == "owners"
    assert body["specialist_allocation"]["assigned_owner_record_count"] == 0
    assert body["specialist_allocation"]["authenticated_agent_count"] == 0
    assert body["decision"]["approval_gate"]["state"] == "REQUIRED_NOT_GRANTED"
    assert body["owner_verification_evidence"]["collected_count"] == 1
    assert body["execution_authority"] == "none"
    assert body["execution_ready"] is False
    assert body["tasks_dispatched"] is False
    assert body["memory_write_performed"] is False

    bad = _api_client().post(
        "/v1/agi-control/cognitive-run/preview",
        json={"evaluated_at": EVAL},
    )
    assert bad.status_code == 422
    assert bad.json()["detail"] == "task_packet_or_objective_input_required"
