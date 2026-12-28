from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from empire_os.agi_control_api import create_agi_control_router
from empire_os.agi_control_plane import build_frontier_task_packet
from empire_os.cognitive_decision import (
    collect_owner_verification_evidence,
    evaluate_plan_decision,
)
from empire_os.cognitive_planner import build_deliberative_plan


REPO_TARGET = {
    "kind": "repository_candidate",
    "proposal_branch": "proposal/athena-test",
    "allowed_paths": ["empire_os/cognitive_planner.py"],
    "required_tests": ["tests/test_cognitive_planner.py"],
}
TASK_KEY = "task_" + "a" * 24


def make_task(**overrides):
    kwargs = {
        "task_id": "athena-owner-verify-1",
        "objective": "Assess supplied evidence and plan a bounded report.",
        "problem_statement": "Create a safe next-step plan from supplied evidence.",
        "task_mode": "analysis",
        "problem_source": "mixed",
        "domain_hints": ["verification"],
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


def make_option(option_id="opt-review", **overrides):
    base = {
        "option_id": option_id,
        "summary": "Review grounded evidence and prepare an assessment report.",
        "rationale": "Uses only grounded evidence in a reversible internal step.",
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
        "steps": [{
            "step_id": "s1",
            "description": "Review supplied evidence and draft the report.",
            "depends_on": [],
            "required_capabilities": ["evidence.read"],
            "evidence_refs": ["media:audio:1"],
            "produces": ["assessment report"],
        }],
    }
    base.update(overrides)
    return base


def clean_plan(*, verification_target=None, task=None, evaluated_at=None):
    first = make_option()
    if verification_target is not None:
        first = make_option(steps=[
            {
                **first["steps"][0],
                "verification_target": verification_target,
            }
        ])
    risky = make_option(
        "opt-risky",
        reversible=False,
        risk_score=0.5,
        expected_cost_cents=200,
        expected_value_cents=900,
    )
    return build_deliberative_plan(
        task or make_task(),
        [first, risky],
        granted_capabilities=["evidence.read"],
        evaluated_at=evaluated_at,
    )


def verification_snapshot(
    task_key,
    *,
    job_age_seconds=0,
    include_summary=True,
    include_item=True,
):
    now = datetime.now(timezone.utc)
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
        "items": [row] if include_item else [],
    }
    return snapshot, now.isoformat()


def test_owner_collection_builds_decision_evidence_without_authentication():
    snapshot, evaluated = verification_snapshot(TASK_KEY)
    plan = clean_plan(
        verification_target={"kind": "completion_task", "task_key": TASK_KEY},
        evaluated_at=evaluated,
    )
    collection = collect_owner_verification_evidence(
        plan, completion_snapshot=snapshot, evaluated_at=evaluated
    )
    assert collection["schema_version"] == (
        "athena.owner_verification_evidence_collection.v1"
    )
    assert collection["plan_ref"] == plan["plan_ref"]
    assert collection["plan_digest"] == plan["plan_digest"]
    assert collection["collected_count"] == 1
    assert collection["unavailable_count"] == 0
    assert collection["execution_authority"] == "none"
    assert collection["evidence_authenticity_verified"] is False
    assert collection["actions_performed"] is False
    assert collection["persistence_performed"] is False
    target = collection["targets"][0]
    assert target["collection_status"] == "COLLECTED"
    assert target["source_owner"] == (
        "empire_os.agi_control_plane.review_task_verification_evidence"
    )
    assert target["owner_record_authenticated"] is False
    assert target["evidence_ref"].startswith("coder_job:coder_job_")
    assert target["task_verification_review_state"] == "REVIEW_REQUIRED"
    assert collection["packets"][0]["schema_version"] == (
        "athena.task-verification-evidence.v1"
    )

    decision = evaluate_plan_decision(
        plan,
        verification_evidence_source="owners",
        owner_verification_evidence=collection,
        evaluated_at=evaluated,
    )
    assert decision["decision_state"] == (
        "INDEPENDENT_EVIDENCE_RECORDED_PENDING_APPROVAL"
    )
    assert decision["verification_evidence_source"] == "owners"
    assert decision["independent_verification"][
        "verification_evidence_source"
    ] == "owners"
    summary = decision["owner_verification_evidence_collection"]
    assert summary["collected_count"] == 1
    assert summary["execution_authority"] == "none"
    assert summary["evidence_authenticity_verified"] is False
    assert summary["targets"][0]["collection_status"] == "COLLECTED"
    evidence = decision["independent_verification"]["targets"][0]["evidence"]
    assert evidence["outcome"] == "PASSED_WITH_LIMITATIONS"
    assert evidence["evidence_source"] == "owners"
    assert evidence["collected_by_existing_owner"] is True
    assert evidence["owner_record_authenticated"] is False
    assert evidence["caller_supplied_packet_not_authenticated"] is False
    assert decision["verification_evidence_authenticity_verified"] is False
    assert decision["claims_verified"] is False
    assert decision["approval_gate"]["state"] == "REQUIRED_NOT_GRANTED"
    assert decision["approval_gate"]["execution_ready"] is False
    assert decision["execution_ready"] is False
    assert decision["execution_authority"] == "none"
    assert decision["production_promotion_allowed"] is False


def test_owner_collection_fails_closed_for_ambiguity_tamper_and_stale_evidence():
    snapshot, evaluated = verification_snapshot(TASK_KEY)
    plan = clean_plan(
        verification_target={"kind": "completion_task", "task_key": TASK_KEY},
        evaluated_at=evaluated,
    )
    collection = collect_owner_verification_evidence(
        plan, completion_snapshot=snapshot, evaluated_at=evaluated
    )

    with pytest.raises(ValueError, match="unsupported_verification_evidence_source"):
        evaluate_plan_decision(
            plan,
            verification_evidence_source="agentos",
            evaluated_at=evaluated,
        )
    with pytest.raises(ValueError, match="ambiguous_verification_evidence_sources"):
        evaluate_plan_decision(
            plan,
            verification_evidence=collection["packets"],
            verification_evidence_source="owners",
            owner_verification_evidence=collection,
            evaluated_at=evaluated,
        )
    with pytest.raises(ValueError, match="ambiguous_verification_evidence_sources"):
        evaluate_plan_decision(
            plan,
            owner_verification_evidence=collection,
            evaluated_at=evaluated,
        )
    with pytest.raises(
        ValueError, match="owner_verification_evidence_collection_required"
    ):
        evaluate_plan_decision(
            plan,
            verification_evidence_source="owners",
            evaluated_at=evaluated,
        )
    tampered = {**collection, "execution_authority": "execute"}
    with pytest.raises(
        ValueError, match="owner_verification_evidence_collection_invalid"
    ):
        evaluate_plan_decision(
            plan,
            verification_evidence_source="owners",
            owner_verification_evidence=tampered,
            evaluated_at=evaluated,
        )
    other_plan = clean_plan(
        task=make_task(task_id="athena-owner-verify-other"),
        verification_target={"kind": "completion_task", "task_key": TASK_KEY},
        evaluated_at=evaluated,
    )
    with pytest.raises(
        ValueError,
        match="owner_verification_evidence_collection_plan_mismatch",
    ):
        evaluate_plan_decision(
            other_plan,
            verification_evidence_source="owners",
            owner_verification_evidence=collection,
            evaluated_at=evaluated,
        )

    missing_snapshot, missing_evaluated = verification_snapshot(
        TASK_KEY, include_item=False
    )
    missing_plan = clean_plan(
        verification_target={"kind": "completion_task", "task_key": TASK_KEY},
        evaluated_at=missing_evaluated,
    )
    missing = collect_owner_verification_evidence(
        missing_plan,
        completion_snapshot=missing_snapshot,
        evaluated_at=missing_evaluated,
    )
    assert missing["collected_count"] == 0
    assert missing["targets"][0]["collection_status"] == "UNAVAILABLE"
    assert missing["targets"][0]["reason"] == (
        "completion_monitor_task_not_found_or_ambiguous"
    )
    awaiting = evaluate_plan_decision(
        missing_plan,
        verification_evidence_source="owners",
        owner_verification_evidence=missing,
        evaluated_at=missing_evaluated,
    )
    assert awaiting["decision_state"] == "AWAITING_INDEPENDENT_VERIFICATION"
    assert (
        f"verification_evidence_required:completion_task:{TASK_KEY}"
        in awaiting["blockers"]
    )

    no_summary_snapshot, no_summary_evaluated = verification_snapshot(
        TASK_KEY, include_summary=False
    )
    no_collection = collect_owner_verification_evidence(
        missing_plan,
        completion_snapshot=no_summary_snapshot,
        evaluated_at=no_summary_evaluated,
    )
    assert no_collection["targets"][0]["collection_status"] == "UNAVAILABLE"
    assert no_collection["targets"][0]["reason"] == (
        "task_verification_result_unavailable"
    )

    none_collection = collect_owner_verification_evidence(
        plan, completion_snapshot=None, evaluated_at=evaluated
    )
    assert none_collection["targets"][0]["reason"] == (
        "completion_monitor_snapshot_unavailable"
    )

    stale_snapshot, stale_evaluated = verification_snapshot(
        TASK_KEY, job_age_seconds=1800
    )
    stale_plan = clean_plan(
        verification_target={"kind": "completion_task", "task_key": TASK_KEY},
        evaluated_at=stale_evaluated,
    )
    stale_collection = collect_owner_verification_evidence(
        stale_plan,
        completion_snapshot=stale_snapshot,
        evaluated_at=stale_evaluated,
    )
    assert stale_collection["collected_count"] == 1
    assert stale_collection["targets"][0][
        "task_verification_review_state"
    ] == "HOLD"
    stale_decision = evaluate_plan_decision(
        stale_plan,
        verification_evidence_source="owners",
        owner_verification_evidence=stale_collection,
        evaluated_at=stale_evaluated,
    )
    assert stale_decision["decision_state"] == "RETURN_FOR_CORRECTION"
    assert (
        f"independent_verification_failed:completion_task:{TASK_KEY}"
        in stale_decision["blockers"]
    )
    assert stale_decision["independent_verification"]["targets"][0][
        "evidence"
    ]["outcome"] == "FAILED_OR_HELD"


def test_owner_collection_leaves_repository_targets_unavailable():
    snapshot, evaluated = verification_snapshot(TASK_KEY)
    plan = clean_plan(verification_target=REPO_TARGET, evaluated_at=evaluated)
    collection = collect_owner_verification_evidence(
        plan, completion_snapshot=snapshot, evaluated_at=evaluated
    )
    assert collection["collected_count"] == 0
    assert collection["targets"][0]["collection_status"] == (
        "NOT_AVAILABLE_REQUIRES_EXECUTION_OWNER"
    )
    assert collection["packets"] == []
    decision = evaluate_plan_decision(
        plan,
        verification_evidence_source="owners",
        owner_verification_evidence=collection,
        evaluated_at=evaluated,
    )
    assert decision["decision_state"] == "AWAITING_INDEPENDENT_VERIFICATION"
    assert decision["independent_verification"]["status"] == "AWAITING_EVIDENCE"
    assert decision["execution_ready"] is False


def _api_client(*, provider="snapshot", authorizer=True, snapshot=None):
    app = FastAPI()
    kwargs = {}
    if provider == "snapshot":
        kwargs["completion_monitor_provider"] = lambda: snapshot
    elif provider == "none":
        kwargs["completion_monitor_provider"] = lambda: None
    elif provider == "raises":
        def _raise():
            raise RuntimeError("provider unavailable")
        kwargs["completion_monitor_provider"] = _raise
    if authorizer is not None:
        kwargs["task_evidence_authorizer"] = lambda _request: authorizer
    app.include_router(create_agi_control_router(**kwargs))
    return TestClient(app)


def test_owner_decision_api_requires_existing_task_evidence_authorization():
    snapshot, evaluated = verification_snapshot(TASK_KEY)
    plan = clean_plan(
        verification_target={"kind": "completion_task", "task_key": TASK_KEY},
        evaluated_at=evaluated,
    )
    payload = {
        "plan": plan,
        "verification_evidence_source": "owners",
        "evaluated_at": evaluated,
    }
    missing = _api_client(provider="snapshot", authorizer=None, snapshot=snapshot)
    denied = missing.post("/v1/agi-control/decision/preview", json=payload)
    assert denied.status_code == 503
    assert denied.json()["detail"] == (
        "athena_task_evidence_authorization_not_configured"
    )

    forbidden = _api_client(
        provider="snapshot", authorizer=False, snapshot=snapshot
    ).post("/v1/agi-control/decision/preview", json=payload)
    assert forbidden.status_code == 403
    assert forbidden.json()["detail"] == (
        "athena_task_evidence_authorization_denied"
    )

    no_snapshot = _api_client(
        provider="none", authorizer=True, snapshot=snapshot
    ).post("/v1/agi-control/decision/preview", json=payload)
    assert no_snapshot.status_code == 503
    assert no_snapshot.json()["detail"] == (
        "athena_completion_monitor_snapshot_unavailable"
    )

    provider_error = _api_client(
        provider="raises", authorizer=True, snapshot=snapshot
    ).post("/v1/agi-control/decision/preview", json=payload)
    assert provider_error.status_code == 503
    assert provider_error.json()["detail"] == (
        "athena_completion_monitor_provider_unavailable"
    )

    ambiguous = _api_client(
        provider="snapshot", authorizer=True, snapshot=snapshot
    ).post(
        "/v1/agi-control/decision/preview",
        json={
            **payload,
            "verification_evidence": [{"schema_version": "unused"}],
        },
    )
    assert ambiguous.status_code == 422
    assert ambiguous.json()["detail"] == (
        "ambiguous_verification_evidence_sources"
    )


def test_owner_decision_api_collects_evidence_and_keeps_approval_gate():
    snapshot, evaluated = verification_snapshot(TASK_KEY)
    plan = clean_plan(
        verification_target={"kind": "completion_task", "task_key": TASK_KEY},
        evaluated_at=evaluated,
    )
    client = _api_client(provider="snapshot", authorizer=True, snapshot=snapshot)
    response = client.post(
        "/v1/agi-control/decision/preview",
        json={
            "plan": plan,
            "verification_evidence_source": "owners",
            "evaluated_at": evaluated,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["decision_state"] == (
        "INDEPENDENT_EVIDENCE_RECORDED_PENDING_APPROVAL"
    )
    assert body["verification_evidence_source"] == "owners"
    assert body["independent_verification"]["targets"][0]["status"] == (
        "SATISFIED"
    )
    assert body["independent_verification"]["targets"][0]["evidence"][
        "evidence_source"
    ] == "owners"
    assert body["owner_verification_evidence_collection"][
        "collected_count"
    ] == 1
    assert body["approval_gate"]["required"] is True
    assert body["approval_gate"]["state"] == "REQUIRED_NOT_GRANTED"
    assert body["execution_ready"] is False
    assert body["execution_authority"] == "none"
    assert body["verification_evidence_authenticity_verified"] is False
    assert body["production_promotion_allowed"] is False

    caller = _api_client(provider=None, authorizer=None).post(
        "/v1/agi-control/decision/preview",
        json={"plan": plan, "evaluated_at": evaluated},
    )
    assert caller.status_code == 200
    caller_body = caller.json()
    assert caller_body["decision_state"] == "AWAITING_INDEPENDENT_VERIFICATION"
    assert caller_body["verification_evidence_source"] == "caller_supplied"
    assert caller_body["owner_verification_evidence_collection"] is None
    assert caller_body["execution_authority"] == "none"
