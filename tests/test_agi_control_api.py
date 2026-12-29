from fastapi import FastAPI
from fastapi.testclient import TestClient

from empire_os.agi_control_api import create_agi_control_router


def client():
    app = FastAPI()
    app.include_router(create_agi_control_router())
    return TestClient(app)


def test_health_does_not_claim_human_level_agi():
    body = client().get("/v1/agi-control/health").json()
    assert body["human_level_agi_claimed"] is False
    assert body["asi_claimed"] is False
    assert body["consequential_autonomy"] is False
    assert body["execution_authority"] == "none"


def test_generation_endpoint_fails_closed_when_runtime_is_not_injected():
    response = client().post(
        "/v1/agi-control/generation",
        json={"prompt": "This request must not reach a model provider."},
    )
    assert response.status_code == 503
    assert response.json()["detail"] == "athena_generation_runtime_not_configured"


def test_cognitive_packet_preview_is_non_executing():
    response = client().post(
        "/v1/agi-control/cognitive-packet/preview",
        json={
            "task_id": "task-1",
            "goal": "Review market opportunity",
            "evidence_refs": ["evidence:1"],
            "world_state_ref": "world:1",
            "options": [{
                "option_id": "o1",
                "summary": "Prepare report",
                "reversible": True,
                "required_authority": "none",
                "evidence_refs": ["evidence:1"],
            }],
            "selected_option_id": "o1",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["execution_ready"] is False
    assert body["execution_performed"] is False
    assert body["private_chain_of_thought_persisted"] is False


def test_invalid_observe_side_effect_is_422():
    response = client().post(
        "/v1/agi-control/cognitive-packet/preview",
        json={
            "task_id": "task-1",
            "goal": "Send something",
            "evidence_refs": ["evidence:1"],
            "world_state_ref": "world:1",
            "authority_mode": "OBSERVE",
            "side_effect_class": "external_communication",
        },
    )
    assert response.status_code == 422


def test_memory_and_capability_surfaces_are_non_executing():
    memory = client().post(
        "/v1/agi-control/memory/query/preview",
        json={
            "task_type": "planning",
            "task_id": "task-2",
            "entity_refs": ["company:1"],
        },
    )
    assert memory.status_code == 200
    assert memory.json()["retrieval_only"] is True
    assert memory.json()["execution_authority"] == "none"

    caps = client().get("/v1/agi-control/capabilities")
    assert caps.status_code == 200
    assert caps.json()["wildcard_capabilities"] is False

    review = client().post(
        "/v1/agi-control/capabilities/review",
        json={"request": {
            "agent_id": "astra",
            "capability": "outreach.send",
            "authority_mode": "OBSERVE",
            "granted_capabilities": ["evidence.read"],
            "approval_present": True,
        }},
    )
    assert review.status_code == 200
    assert review.json()["permitted"] is False
    assert review.json()["execution_performed"] is False


def test_intelligence_architecture_and_quant_route_are_nonexecuting():
    architecture = client().get(
        "/v1/agi-control/intelligence/architecture"
    )
    assert architecture.status_code == 200
    body = architecture.json()
    assert body["model_provider_agnostic"] is True
    assert body["future_intelligence_currently_claimed_available"] is False
    assert body["execution_authority"] == "none"

    route = client().post(
        "/v1/agi-control/intelligence/route/preview",
        json={
            "task": "monte_carlo",
            "messages": [],
        },
    )
    assert route.status_code == 200
    routed = route.json()
    assert routed["engine"] == "quant_brain"
    assert routed["intelligence_class"] == "deterministic_quant"
    assert routed["authority_inherited_from_intelligence"] is False
    assert routed["execution_authority"] == "none"



def test_agi_orchestration_preview_is_nonexecuting():
    response = client().post(
        "/v1/agi-control/orchestration/preview",
        json={
            "task_id": "agi-orch-1",
            "goal": "Coordinate predictive intelligence",
            "world_state_ref": "world:latest",
            "evidence_refs": ["evidence:1"],
            "predictive_revenue": {
                "status": "AVAILABLE",
                "predicted_revenue_cents": 120000,
                "actual_revenue": False,
            },
            "predictive_cloud": {
                "status": "AVAILABLE",
                "cloud_operating_score": 82,
                "constraints": {"state": "CLEAR"},
                "actual_revenue": False,
            },
            "future_trend": {
                "status": "AVAILABLE",
                "future_opportunity_status": "AVAILABLE",
                "direction": "up",
                "trend_confidence": 0.8,
                "trend_opportunity_alignment": 0.7,
                "causal_claim": False,
            },
            "quantum_optimization": {
                "status": "AVAILABLE",
                "qaoa_ready": True,
                "model_type": "QUBO",
                "external_solver_called": False,
                "quantum_advantage_claimed": False,
            },
            "economic_memory": {
                "status": "OBSERVED",
                "verified_outcomes_only_for_outcome_conditioned_memory": True,
                "outcome_conditioned_memory_count": 2,
                "model_weight_mutation_authorized": False,
            },
            "entity_refs": ["buyer:1"],
            "topic_keys": ["predictive_revenue", "quantum"],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["human_level_agi_claimed"] is False
    assert body["execution_ready"] is False
    assert body["external_action_performed"] is False
    assert body["execution_authority"] == "none"
    assert body["verification_requirements"][
        "classical_reference_required_for_quantum_claim"
    ] is True


def test_generation_endpoint_fails_closed_without_runtime():
    response = client().post(
        "/v1/agi-control/generation",
        json={"prompt": "Render a status panel"},
    )
    assert response.status_code == 503
    assert response.json()["detail"] == "athena_generation_runtime_not_configured"


def test_generation_endpoint_rejects_oversized_output_budget():
    response = client().post(
        "/v1/agi-control/generation",
        json={"prompt": "Render a status panel", "max_output_tokens": 513},
    )
    assert response.status_code == 422


def test_generation_endpoint_rejects_unknown_request_fields():
    response = client().post(
        "/v1/agi-control/generation",
        json={"prompt": "Render a status panel", "model": "untrusted-model"},
    )
    assert response.status_code == 422


def test_cognitive_world_state_preview_is_read_only_and_preserves_event_hypotheses():
    response = client().post(
        "/v1/agi-control/world-state/preview",
        json={
            "generated_at": "2026-12-27T12:00:01Z",
            "fusion_result": {
                "schema_version": "athena.cognitive_fusion.v1",
                "evaluated_at": "2026-12-27T12:00:00Z",
                "beliefs": [{
                    "subject_ref": "scene:1",
                    "predicate": "hazard_cue",
                    "value": "glass_breaking",
                    "support_score": 0.86,
                    "support_count": 1,
                    "independent_source_count": 1,
                    "observation_ids": ["obs:1"],
                    "evidence_refs": ["media:audio:1#t=1.0-2.0"],
                    "modalities": ["audio"],
                    "observed_at": ["2026-12-27T12:00:00Z"],
                    "temporal_spans": [{
                        "start_seconds": 1.0,
                        "end_seconds": 2.0,
                        "evidence_ref": "media:audio:1#t=1.0-2.0",
                    }],
                    "epistemic_status": "SUPPORTED_HYPOTHESIS",
                }],
                "conflicts": [],
                "risk_assessments": [{
                    "subject_ref": "scene:1",
                    "risk_cue": "hazard_cue",
                    "cue_value": "glass_breaking",
                    "status": "POSSIBLE_CUE",
                    "confirmed_danger": False,
                    "external_escalation_authorised": False,
                }],
                "requested_observations": [],
                "evidence_count": 1,
                "execution_authority": "none",
                "external_actions_performed": False,
            },
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["state"] == "EVIDENCE_PRESENT"
    assert body["events"][0]["status"] == "HYPOTHESIS_NOT_CONFIRMED"
    assert body["risk_assessments"][0]["confirmed_danger"] is False
    assert body["execution_authority"] == "none"
    assert body["persistence_performed"] is False


def test_cognitive_world_state_preview_rejects_invalid_fusion_contract():
    response = client().post(
        "/v1/agi-control/world-state/preview",
        json={"fusion_result": {"schema_version": "wrong"}},
    )
    assert response.status_code == 422
    assert response.json()["detail"] == "fusion_schema_mismatch"


def test_recursive_self_improvement_api_evaluates_bounded_cycle_without_mutation():
    response = client().post(
        "/v1/agi-control/rsi/cycle/preview",
        json={
            "max_cycles": 1,
            "cycles": [{
                "cycle_id": "api-rsi-1",
                "objective": "Improve multimodal evidence grounding",
                "baseline_ref": "artifact:baseline",
                "candidate_ref": "artifact:candidate",
                "outcome_ref": "outcome:verified",
                "evaluation_ref": "evaluation:heldout",
                "shadow_ref": "shadow:comparison",
                "policy_review_ref": "policy:review",
                "evaluator_ref": "evaluator:independent",
                "candidate_scope": "adapter_candidate",
                "verified_outcome": True,
                "evaluation_passed": True,
                "shadow_passed": True,
                "policy_review_passed": True,
                "synthetic_only": False,
                "independent_evaluator": True,
                "metrics": {
                    "grounded_accuracy": {
                        "baseline": 0.70, "candidate": 0.79, "direction": "higher"
                    }
                },
            }],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["promotion_state"] == "HELD"
    assert body["latest_candidate_ref"] == "artifact:candidate"
    assert body["production_mutation_performed"] is False
    assert body["execution_authority"] == "none"


def test_recursive_self_improvement_api_rejects_more_than_ten_cycles():
    response = client().post(
        "/v1/agi-control/rsi/cycle/preview",
        json={"max_cycles": 11, "cycles": []},
    )
    assert response.status_code == 422



def test_cognitive_attention_preview_ranks_candidates_without_scheduling():
    response = client().post(
        "/v1/agi-control/attention/preview",
        json={
            "evaluated_at": "2026-12-28T01:00:00Z",
            "candidates": [
                {"candidate_id": "urgent", "priority": 0.5, "due_at": "2026-12-28T01:30:00Z"},
                {"candidate_id": "pinned", "priority": 0.2, "user_pinned": True},
            ],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["ranked_candidates"][0]["candidate_id"] == "urgent"
    assert body["execution_authority"] == "none"
    assert body["tasks_scheduled"] is False


def test_cognitive_attention_preview_rejects_duplicate_candidates():
    response = client().post(
        "/v1/agi-control/attention/preview",
        json={
            "evaluated_at": "2026-12-28T01:00:00Z",
            "candidates": [
                {"candidate_id": "duplicate"},
                {"candidate_id": "duplicate"},
            ],
        },
    )
    assert response.status_code == 422
    assert response.json()["detail"] == "duplicate_candidate_id"



def test_metacognitive_review_api_holds_missing_evidence_and_never_verifies_claims():
    response = client().post(
        "/v1/agi-control/metacognition/review",
        json={
            "result_id": "answer-api-1",
            "claims": [{"claim_id": "c1", "statement": "Observed event",
                        "claim_type": "observation", "confidence": 0.9,
                        "evidence_refs": ["missing:1"]}],
            "available_evidence_refs": [],
            "required_criteria": ["source_check"],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["review_state"] == "HOLD"
    assert body["claims_verified"] is False
    assert body["independent_verification"] == "REQUIRED"
    assert body["execution_authority"] == "none"


def test_metacognitive_review_api_rejects_invalid_claim_type():
    response = client().post(
        "/v1/agi-control/metacognition/review",
        json={"result_id": "answer-api-2", "claims": [
            {"claim_id": "c1", "statement": "Claim", "claim_type": "fact",
             "confidence": 0.8, "evidence_refs": []}
        ]},
    )
    assert response.status_code == 422


def test_cognitive_feedback_preview_connects_attention_metacognition_and_world_state():
    response = client().post(
        "/v1/agi-control/cognitive-feedback/preview",
        json={
            "attention_plan": {
                "schema_version": "athena.cognitive_attention.v1",
                "evaluated_at": "2026-12-28T01:00:00Z",
                "ranked_candidates": [{
                    "candidate_id": "task-feedback-1",
                    "objective": "Investigate a low-confidence observation",
                    "attention_score": 0.8,
                    "evidence_refs": ["media:1"],
                }],
                "execution_authority": "none",
            },
            "metacognitive_review": {
                "schema_version": "athena.metacognitive_review.v1",
                "result_id": "result-feedback-1",
                "review_state": "REVIEW_REQUIRED",
                "issue_codes": ["low_confidence_claims"],
                "claims_verified": False,
                "execution_authority": "none",
            },
            "world_state": {
                "schema_version": "athena.cognitive_world_state.v1",
                "generated_at": "2026-12-28T01:00:01Z",
                "source_evaluated_at": "2026-12-28T01:00:00Z",
                "state": "EVIDENCE_PRESENT",
                "entities": [{"claims": [{"evidence_refs": ["media:1"]}]}],
                "conflicts": [],
                "unknowns": [],
                "requested_observations": [],
                "execution_authority": "none",
                "persistence_performed": False,
            },
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["investigation_queue"][0]["candidate_id"] == "task-feedback-1"
    assert body["investigation_queue"][0]["linked_world_evidence_refs"] == ["media:1"]
    assert body["investigation_queue"][0]["rsi_execution_authorized"] is False
    assert body["execution_authority"] == "none"
    assert body["persistence_performed"] is False


def test_cognitive_feedback_preview_rejects_untrusted_authority():
    payload = {
        "attention_plan": {
            "schema_version": "athena.cognitive_attention.v1",
            "evaluated_at": "2026-12-28T01:00:00Z",
            "ranked_candidates": [],
            "execution_authority": "GUARDED_EXECUTE",
        },
        "metacognitive_review": {
            "schema_version": "athena.metacognitive_review.v1",
            "result_id": "result-feedback-2",
            "review_state": "HOLD",
            "claims_verified": False,
            "execution_authority": "none",
        },
        "world_state": {
            "schema_version": "athena.cognitive_world_state.v1",
            "generated_at": "2026-12-28T01:00:01Z",
            "source_evaluated_at": "2026-12-28T01:00:00Z",
            "state": "UNKNOWN",
            "entities": [],
            "conflicts": [],
            "unknowns": [],
            "requested_observations": [],
            "execution_authority": "none",
            "persistence_performed": False,
        },
    }
    response = client().post("/v1/agi-control/cognitive-feedback/preview", json=payload)
    assert response.status_code == 422
    assert response.json()["detail"] == "attention_plan_authority_invalid"


def test_attention_from_completion_monitor_preview_uses_existing_task_monitor_contract():
    response = client().post(
        "/v1/agi-control/attention/from-completion-monitor/preview",
        json={
            "evaluated_at": "2026-12-28T01:01:00Z",
            "monitor_snapshot": {
                "schema_version": "empire.completion-task-monitor.v1",
                "status": "AVAILABLE", "mode": "OBSERVE",
                "generated_at": "2026-12-28T01:00:00Z", "source_age_seconds": 10,
                "execution_authority": "none", "monitoring_not_dispatch": True,
                "automatic_checklist_mutation_allowed": False,
                "checklist": {"checked_done_is_not_independent_production_proof": True},
                "items": [{
                    "task_key": "task_" + "b" * 24, "section": "ATHENA",
                    "task": "Connect verified task outcomes", "state": "NEEDS_LIVE_PROOF",
                    "priority_order": 2, "state_age_seconds": 900,
                    "attention_required": True,
                }],
            },
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["source_adapter"] == "empire.completion-task-monitor.v1"
    assert body["ranked_candidates"][0]["candidate_id"] == "task_" + "b" * 24
    assert body["task_state_is_not_outcome_proof"] is True
    assert body["execution_authority"] == "none"


def test_attention_from_completion_monitor_preview_rejects_stale_snapshot():
    response = client().post(
        "/v1/agi-control/attention/from-completion-monitor/preview",
        json={
            "evaluated_at": "2026-12-28T01:00:00Z",
            "monitor_snapshot": {
                "schema_version": "empire.completion-task-monitor.v1",
                "status": "AVAILABLE", "mode": "OBSERVE",
                "generated_at": "2026-12-28T00:00:00Z", "source_age_seconds": 10,
                "execution_authority": "none", "monitoring_not_dispatch": True,
                "automatic_checklist_mutation_allowed": False,
                "checklist": {"checked_done_is_not_independent_production_proof": True},
                "items": [],
            },
        },
    )
    assert response.status_code == 422


def test_live_completion_monitor_provider_drives_read_only_attention_plan():
    from datetime import datetime, timezone

    task_key = "task_" + "a" * 24
    snapshot = {
        "schema_version": "empire.completion-task-monitor.v1",
        "status": "AVAILABLE",
        "mode": "OBSERVE",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_age_seconds": 0,
        "execution_authority": "none",
        "monitoring_not_dispatch": True,
        "automatic_checklist_mutation_allowed": False,
        "external_execution_performed": False,
        "checklist": {
            "checked_done_is_not_independent_production_proof": True,
        },
        "items": [{
            "task_key": task_key,
            "attention_required": True,
            "priority_order": 1,
            "state_age_seconds": 60,
            "state": "NEEDS_WIRING_OR_TEST_FIX",
            "section": "ATHENA",
            "task": "Connect canonical completion monitor",
        }],
    }
    app = FastAPI()
    app.include_router(
        create_agi_control_router(
            completion_monitor_provider=lambda: snapshot,
            task_evidence_authorizer=lambda _request: True,
        )
    )

    response = TestClient(app).get(
        "/v1/agi-control/attention/from-completion-monitor/preview"
    )

    assert response.status_code == 200
    body = response.json()
    assert body["source_adapter"] == "empire.completion-task-monitor.v1"
    assert body["candidate_count"] == 1
    assert body["task_state_is_not_outcome_proof"] is True
    assert body["checklist_done_is_not_production_proof"] is True
    assert body["execution_authority"] == "none"


def test_live_completion_monitor_attention_fails_closed_without_provider():
    response = client().get(
        "/v1/agi-control/attention/from-completion-monitor/preview"
    )
    assert response.status_code == 503
    assert response.json()["detail"] == (
        "athena_completion_monitor_provider_not_configured"
    )


def test_live_completion_monitor_attention_fails_closed_when_snapshot_missing():
    app = FastAPI()
    app.include_router(
        create_agi_control_router(
            completion_monitor_provider=lambda: None,
            task_evidence_authorizer=lambda _request: True,
        )
    )
    response = TestClient(app).get(
        "/v1/agi-control/attention/from-completion-monitor/preview"
    )
    assert response.status_code == 503
    assert response.json()["detail"] == (
        "athena_completion_monitor_snapshot_unavailable"
    )


def _task_verification_snapshot(*, job_age_seconds=0, include_summary=True):
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    task_key = "task_" + "b" * 24
    job_id = "coder_job_" + "c" * 32
    report_hash = "d" * 64
    summary = {
        "schema_version": "empire.coder-verification-summary.v1",
        "job_id": job_id,
        "job_status": "COMPLETED",
        "job_updated_at": (
            now - timedelta(seconds=job_age_seconds)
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
    row = {
        "task_key": task_key,
        "item_id": "check_" + "e" * 16,
        "state": "NEEDS_LIVE_PROOF",
        "verification_job_id": job_id,
    }
    if include_summary:
        row["verification_result_summary"] = summary
    snapshot = {
        "schema_version": "empire.completion-task-monitor.v1",
        "status": "AVAILABLE",
        "mode": "OBSERVE",
        "generated_at": now.isoformat(),
        "source_age_seconds": 0,
        "execution_authority": "none",
        "monitoring_not_dispatch": True,
        "automatic_checklist_mutation_allowed": False,
        "external_execution_performed": False,
        "checklist": {
            "checked_done_is_not_independent_production_proof": True,
        },
        "items": [row],
    }
    return task_key, snapshot


def test_task_verification_metacognition_reviews_actual_linked_job_result():
    task_key, snapshot = _task_verification_snapshot()
    app = FastAPI()
    app.include_router(
        create_agi_control_router(
            completion_monitor_provider=lambda: snapshot,
            task_evidence_authorizer=lambda _request: True,
        )
    )

    response = TestClient(app).get(
        "/v1/agi-control/metacognition/task-verification/preview",
        params={"task_key": task_key},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "AVAILABLE"
    assert body["verification"]["verdict"] == "PASS"
    assert body["verification"]["check_count"] == 3
    assert body["review"]["review_state"] == "REVIEW_REQUIRED"
    assert body["review"]["claims_verified"] is False
    assert body["review"]["evidence_authenticity_verified"] is False
    assert body["production_outcome_verified"] is False
    assert body["execution_authority"] == "none"
    assert body["actions_performed"] is False
    assert body["persistence_performed"] is False


def test_task_verification_metacognition_holds_historical_result():
    task_key, snapshot = _task_verification_snapshot(job_age_seconds=1800)
    app = FastAPI()
    app.include_router(
        create_agi_control_router(
            completion_monitor_provider=lambda: snapshot,
            task_evidence_authorizer=lambda _request: True,
        )
    )

    response = TestClient(app).get(
        "/v1/agi-control/metacognition/task-verification/preview",
        params={"task_key": task_key},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["verification"]["result_is_fresh"] is False
    assert body["review"]["review_state"] == "HOLD"
    assert "verification_result_fresh" in body["review"]["missing_acceptance_criteria"]


def test_task_verification_metacognition_fails_closed_without_job_result():
    task_key, snapshot = _task_verification_snapshot(include_summary=False)
    app = FastAPI()
    app.include_router(
        create_agi_control_router(
            completion_monitor_provider=lambda: snapshot,
            task_evidence_authorizer=lambda _request: True,
        )
    )

    response = TestClient(app).get(
        "/v1/agi-control/metacognition/task-verification/preview",
        params={"task_key": task_key},
    )

    assert response.status_code == 404


def test_live_task_evidence_fails_closed_without_trusted_authorizer():
    task_key, snapshot = _task_verification_snapshot()
    app = FastAPI()
    app.include_router(
        create_agi_control_router(completion_monitor_provider=lambda: snapshot)
    )
    response = TestClient(app).get(
        "/v1/agi-control/metacognition/task-verification/preview",
        params={"task_key": task_key},
    )
    assert response.status_code == 503
    assert response.json()["detail"] == (
        "athena_task_evidence_authorization_not_configured"
    )


def test_live_task_evidence_denies_when_authorizer_rejects():
    task_key, snapshot = _task_verification_snapshot()
    app = FastAPI()
    app.include_router(
        create_agi_control_router(
            completion_monitor_provider=lambda: snapshot,
            task_evidence_authorizer=lambda _request: False,
        )
    )
    response = TestClient(app).get(
        "/v1/agi-control/metacognition/task-verification/preview",
        params={"task_key": task_key},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == (
        "athena_task_evidence_authorization_denied"
    )


def test_live_completion_monitor_attention_fails_closed_without_trusted_authorizer():
    task_key = "task_" + "f" * 24
    snapshot = {
        "schema_version": "empire.completion-task-monitor.v1",
        "status": "AVAILABLE",
        "mode": "OBSERVE",
        "generated_at": "2026-12-28T00:00:00+00:00",
        "source_age_seconds": 0,
        "execution_authority": "none",
        "monitoring_not_dispatch": True,
        "automatic_checklist_mutation_allowed": False,
        "external_execution_performed": False,
        "checklist": {
            "checked_done_is_not_independent_production_proof": True,
        },
        "items": [{
            "task_key": task_key,
            "attention_required": True,
            "priority_order": 1,
            "state_age_seconds": 0,
            "state": "NEEDS_LIVE_PROOF",
            "section": "ATHENA",
            "task": "Verify task evidence authorization",
        }],
    }
    app = FastAPI()
    app.include_router(
        create_agi_control_router(completion_monitor_provider=lambda: snapshot)
    )
    response = TestClient(app).get(
        "/v1/agi-control/attention/from-completion-monitor/preview"
    )
    assert response.status_code == 503
    assert response.json()["detail"] == (
        "athena_task_evidence_authorization_not_configured"
    )
