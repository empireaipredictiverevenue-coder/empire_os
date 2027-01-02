from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from empire_os.agi_control_api import create_agi_control_router
from empire_os.agi_control_plane import (
    build_frontier_task_packet,
    review_task_verification_evidence,
)
from empire_os.cognitive_decision import (
    collect_owner_verification_evidence,
    evaluate_plan_decision,
    review_deliberative_plan,
)
from empire_os.cognitive_planner import (
    build_deliberative_plan,
    run_cognitive_cycle_preview,
)


EVAL = "2026-12-28T12:00:00Z"

REPO_TARGET = {
    "kind": "repository_candidate",
    "proposal_branch": "proposal/athena-test",
    "allowed_paths": ["empire_os/cognitive_planner.py"],
    "required_tests": ["tests/test_cognitive_planner.py"],
}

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
        "task_id": "athena-decision-1",
        "objective": "Assess supplied evidence and plan a bounded report.",
        "problem_statement": "Create a safe next-step plan from supplied evidence.",
        "task_mode": "analysis",
        "problem_source": "mixed",
        "domain_hints": ["acoustics", "safety"],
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
        "steps": [
            {
                "step_id": "s1",
                "description": "Review supplied evidence and draft the report.",
                "depends_on": [],
                "required_capabilities": ["evidence.read"],
                "evidence_refs": ["media:audio:1"],
                "produces": ["assessment report"],
            }
        ],
    }
    base.update(overrides)
    return base


def make_risky_option(**overrides):
    defaults = {
        "reversible": False,
        "risk_score": 0.5,
        "expected_cost_cents": 200,
        "expected_value_cents": 900,
    }
    defaults.update(overrides)
    return make_option("opt-risky", **defaults)


def clean_options(*, verification_target=None):
    first = make_option()
    if verification_target is not None:
        first = make_option(
            steps=[
                {
                    **first["steps"][0],
                    "verification_target": verification_target,
                }
            ]
        )
    return [first, make_risky_option()]


def clean_plan(*, verification_target=None, options=None, task=None, **plan_kwargs):
    kwargs = {
        "granted_capabilities": ["evidence.read"],
        "evaluated_at": EVAL,
    }
    kwargs.update(plan_kwargs)
    return build_deliberative_plan(
        task or make_task(),
        options if options is not None else clean_options(
            verification_target=verification_target
        ),
        **kwargs,
    )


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


def candidate_evidence(
    branch="proposal/athena-test",
    *,
    passed=True,
    returncode=0,
    checks=None,
    **overrides,
):
    if checks is None:
        checks = [
            {
                "kind": "pytest",
                "targets": ["tests/test_cognitive_planner.py"],
                "returncode": returncode,
                "output_tail": "1 passed" if passed else "1 failed",
            }
        ]
    packet = {
        "schema_version": "empire.candidate-verification.v1",
        "proposal_branch": branch,
        "base_branch": "agent/data-cloud-wave4",
        "changed_paths": ["empire_os/cognitive_planner.py"],
        "rejected_paths": [],
        "checks": checks,
        "passed": passed,
        "production_mutation": False,
        "production_merge": False,
        "production_deploy": False,
        "execution_authority": "none",
        "proposal_commit": "a" * 40,
        "candidate_patch_path": (
            "runtime/execution_plane/candidate_patches/test.patch"
        ),
    }
    packet.update(overrides)
    return packet


def gate_evidence(
    inner,
    *,
    promptfoo_required=False,
    awaiting_promptfoo=False,
    candidate_gate_passed=True,
    **overrides,
):
    packet = {
        "schema_version": "empire.execution-plane-candidate-gate.v1",
        "proposal_branch": inner["proposal_branch"],
        "candidate_verification": inner,
        "promptfoo_required": promptfoo_required,
        "promptfoo_request": (
            {"queued": True, "execution_authority": "none"}
            if awaiting_promptfoo
            else None
        ),
        "post_merge_swarm_lanes": ["athena_intelligence"],
        "candidate_gate_passed": candidate_gate_passed,
        "awaiting_promptfoo": awaiting_promptfoo,
        "production_promotion_allowed": False,
        "execution_authority": "none",
    }
    packet.update(overrides)
    return packet


def _verification_snapshot(task_key, *, job_age_seconds=0):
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
        "verification_result_summary": summary,
    }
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
    return snapshot, now.isoformat()


def test_plan_review_uses_existing_metacognitive_owner_and_covers_dimensions():
    plan = clean_plan()
    review = review_deliberative_plan(plan, evaluated_at=EVAL)
    assert review["schema_version"] == "athena.plan_metacognitive_review.v1"
    assert review["review"]["schema_version"] == "athena.metacognitive_review.v1"
    assert review["review_state"] == "REVIEW_REQUIRED"
    assert review["missing_criteria"] == []
    assert review["review"]["claims_verified"] is False
    assert review["review"]["independent_verification"] == "REQUIRED"
    assert review["review"]["execution_authority"] == "none"
    assert review["review"]["actions_performed"] is False
    dimensions = {
        row["dimension"]: row["status"]
        for row in review["evaluation_dimensions"]
    }
    assert set(dimensions) == {
        "evidence_quality_and_provenance",
        "contradictions_and_uncertainty",
        "missing_information",
        "unsupported_assumptions",
        "alternative_explanations_and_options",
        "dependency_completeness",
        "feasibility_resource_and_cost",
        "safety_and_security",
        "specialist_authenticity_and_availability",
        "permission_and_authority_boundaries",
        "measurable_acceptance_criteria",
    }
    assert all(status != "GAP" for status in dimensions.values())
    assert "world_state_not_supplied" in review["known_unknowns"]
    assert (
        "plan_evidence_authenticity_not_independently_verified"
        in review["known_unknowns"]
    )
    assert (
        "capability_grants_are_caller_supplied_and_require_governor_verification"
        in review["known_unknowns"]
    )
    assert review["claims_verified"] is False
    assert review["execution_authority"] == "none"
    assert review["execution_ready"] is False
    assert review["execution_performed"] is False
    assert review["tasks_scheduled"] is False
    assert review["persistence_performed"] is False
    assert review["private_chain_of_thought_persisted"] is False


def test_plan_review_holds_missing_cost_risk_and_alternative():
    bare = make_option(
        risk_score=None, expected_cost_cents=None, expected_value_cents=None
    )
    plan = build_deliberative_plan(
        make_task(),
        [bare],
        granted_capabilities=["evidence.read"],
        evaluated_at=EVAL,
    )
    assert plan["plan_state"] == "READY_FOR_INDEPENDENT_REVIEW"
    review = review_deliberative_plan(plan, evaluated_at=EVAL)
    assert review["review_state"] == "HOLD"
    assert review["review"]["review_state"] == "HOLD"
    missing = set(review["missing_criteria"])
    assert {
        "alternative_options_compared",
        "resource_and_cost_assessment_present",
        "risk_assessment_present",
    } <= missing
    corrections = set(review["correction_actions"])
    assert {
        "add_second_candidate_plan_option",
        "add_expected_cost_and_value_estimates",
        "add_risk_score_estimate",
    } <= corrections
    dimensions = {
        row["dimension"]: row["status"]
        for row in review["evaluation_dimensions"]
    }
    assert dimensions["alternative_explanations_and_options"] == "GAP"
    assert dimensions["feasibility_resource_and_cost"] == "GAP"


def test_plan_review_holds_unauthenticated_specialist_resolution():
    source_step = {
        **make_option()["steps"][0],
        "specialist_discipline": "acoustic analysis",
    }
    plan = build_deliberative_plan(
        make_task(specialist_disciplines=["acoustic analysis"]),
        [make_option(steps=[source_step]), make_risky_option()],
        available_specialists=SPECIALISTS,
        granted_capabilities=["evidence.read"],
        evaluated_at=EVAL,
    )
    assert plan["plan_state"] == "READY_FOR_INDEPENDENT_REVIEW"
    plan_ = plan["selected_plan"]
    assert (
        plan_["steps"][0]["specialist_resolution"]["status"]
        == "RESOLVED_CALLER_SUPPLIED"
    )
    assert plan_["steps"][0]["specialist_resolution"]["authenticated"] is False
    review = review_deliberative_plan(plan, evaluated_at=EVAL)
    assert review["review_state"] == "HOLD"
    assert "specialist_availability_authenticated" in review["missing_criteria"]
    assert (
        "specialist_resolution_is_caller_supplied_and_unauthenticated"
        in review["known_unknowns"]
    )
    assert (
        "resolve_specialists_through_authenticated_agentos_or_skillforge_owner"
        in review["correction_actions"]
    )


def test_decision_returns_for_correction_without_approval_and_fails_closed():
    bare = make_option(risk_score=None)
    held_for_review_plan = build_deliberative_plan(
        make_task(),
        [bare],
        granted_capabilities=["evidence.read"],
        evaluated_at=EVAL,
    )
    decision = evaluate_plan_decision(held_for_review_plan, evaluated_at=EVAL)
    assert decision["schema_version"] == "athena.cognitive_decision.v1"
    assert decision["decision_state"] == "RETURN_FOR_CORRECTION"
    assert any(
        blocker.startswith("metacognitive_review:")
        for blocker in decision["blockers"]
    )
    assert decision["approval_gate"]["required"] is True
    assert decision["approval_gate"]["state"] == "REQUIRED_NOT_GRANTED"
    assert decision["approval_gate"]["execution_ready"] is False
    assert decision["independent_verification"]["status"] == "NO_BOUND_TARGET"
    assert decision["execution_ready"] is False
    assert decision["execution_authority"] == "none"
    assert decision["execution_performed"] is False
    assert decision["tasks_scheduled"] is False
    assert decision["persistence_performed"] is False
    assert decision["claims_verified"] is False
    assert decision["evidence_authenticity_verified"] is False
    assert decision["production_promotion_allowed"] is False
    assert decision["outcome_learning"]["status"] == "NOT_PERFORMED"

    tampered = {**held_for_review_plan, "execution_authority": "execute"}
    with pytest.raises(ValueError, match="plan_authority_invalid"):
        review_deliberative_plan(tampered, evaluated_at=EVAL)
    tampered_ready = {**held_for_review_plan, "execution_ready": True}
    with pytest.raises(ValueError, match="plan_execution_ready_invalid"):
        evaluate_plan_decision(tampered_ready, evaluated_at=EVAL)


def test_planner_accepts_and_validates_verification_targets():
    plan = clean_plan(verification_target=REPO_TARGET)
    target = plan["selected_plan"]["steps"][0]["verification_target"]
    assert target == {
        "kind": "repository_candidate",
        "proposal_branch": "proposal/athena-test",
        "allowed_paths": ["empire_os/cognitive_planner.py"],
        "required_tests": ["tests/test_cognitive_planner.py"],
        "ai_behavior_change": False,
    }
    assert plan["plan_digest"] != clean_plan()["plan_digest"]
    changed = {**REPO_TARGET, "ai_behavior_change": True}
    assert clean_plan(verification_target=changed)["selected_plan"]["steps"][0][
        "verification_target"
    ]["ai_behavior_change"] is True

    task_key = "task_" + "a" * 24
    completion = clean_plan(
        verification_target={"kind": "completion_task", "task_key": task_key}
    )
    assert completion["selected_plan"]["steps"][0]["verification_target"] == {
        "kind": "completion_task",
        "task_key": task_key,
    }

    step = make_option()["steps"][0]

    def with_target(target_value):
        return build_deliberative_plan(
            make_task(),
            [make_option(steps=[{**step, "verification_target": target_value}])],
            granted_capabilities=["evidence.read"],
            evaluated_at=EVAL,
        )

    with pytest.raises(ValueError, match="verification_allowed_paths_required"):
        with_target(
            {k: v for k, v in REPO_TARGET.items() if k != "allowed_paths"}
        )
    with pytest.raises(ValueError, match="verification_required_tests_required"):
        with_target({**REPO_TARGET, "required_tests": []})
    with pytest.raises(ValueError, match="verification_test_path_invalid"):
        with_target({**REPO_TARGET, "required_tests": ["empire_os/foo.py"]})
    with pytest.raises(ValueError, match="verification_allowed_path_invalid"):
        with_target({**REPO_TARGET, "allowed_paths": ["../escape.py"]})
    with pytest.raises(ValueError, match="verification_allowed_path_invalid"):
        with_target({**REPO_TARGET, "allowed_paths": ["/absolute/path.py"]})
    with pytest.raises(ValueError, match="unsupported_verification_target_kind"):
        with_target({"kind": "external_webhook"})
    with pytest.raises(ValueError, match="verification_task_key_invalid"):
        with_target({"kind": "completion_task", "task_key": "task_short"})
    with pytest.raises(ValueError, match="verification_ai_behavior_change_must_be_boolean"):
        with_target({**REPO_TARGET, "ai_behavior_change": "yes"})


def test_decision_awaits_bound_independent_verification_handoff():
    plan = clean_plan(verification_target=REPO_TARGET)
    decision = evaluate_plan_decision(plan, evaluated_at=EVAL)
    assert (
        decision["decision_state"]
        == "AWAITING_INDEPENDENT_VERIFICATION"
    )
    verification = decision["independent_verification"]
    assert verification["status"] == "AWAITING_EVIDENCE"
    assert verification["verification_evidence_authenticity_verified"] is False
    assert verification["claims_verified"] is False
    assert len(verification["verification_requests"]) == 1
    request = verification["verification_requests"][0]
    assert request["target_key"] == (
        "repository_candidate:proposal/athena-test"
    )
    assert "execution_plane_verification" in request["handoff_owner"]
    assert request["proposal_branch"] == "proposal/athena-test"
    assert request["required_tests"] == ["tests/test_cognitive_planner.py"]
    assert request["queued"] is False
    assert request["execution_authority"] == "none"
    assert (
        request["existing_verification_plan_owner"]
        == "plan_candidate_verification"
    )
    if request["existing_verification_plan_available"]:
        existing = request["existing_verification_plan"]
        assert existing["pytest_targets"] == ["tests/test_cognitive_planner.py"]
        assert existing["promptfoo_required"] is False
        assert existing["production_promotion_allowed"] is False
        assert existing["execution_authority"] == "none"
    else:
        assert request["existing_verification_plan_unavailable_reason"]
    assert verification["targets"][0]["status"] == "AWAITING_EVIDENCE"
    assert decision["approval_gate"]["state"] == "REQUIRED_NOT_GRANTED"
    assert decision["execution_ready"] is False


def test_decision_requires_bound_target_for_verification_evidence():
    plan = clean_plan()
    decision = evaluate_plan_decision(plan, evaluated_at=EVAL)
    assert (
        decision["decision_state"]
        == "AWAITING_INDEPENDENT_VERIFICATION"
    )
    assert decision["independent_verification"]["status"] == "NO_BOUND_TARGET"
    assert "no_bound_independent_verification_target" in decision["blockers"]
    assert (
        "bind_selected_plan_to_existing_independent_verification_owner"
        in decision["correction_actions"]
    )
    with pytest.raises(
        ValueError, match="verification_evidence_not_bound_to_selected_plan"
    ):
        evaluate_plan_decision(
            plan,
            verification_evidence=[candidate_evidence()],
            evaluated_at=EVAL,
        )


def test_decision_accepts_passed_candidate_evidence_and_keeps_approval_gate():
    plan = clean_plan(verification_target=REPO_TARGET)
    decision = evaluate_plan_decision(
        plan,
        verification_evidence=[candidate_evidence()],
        evaluated_at=EVAL,
    )
    assert (
        decision["decision_state"]
        == "INDEPENDENT_EVIDENCE_RECORDED_PENDING_APPROVAL"
    )
    verification = decision["independent_verification"]
    assert verification["status"] == "EVIDENCE_RECORDED"
    assert verification["targets"][0]["status"] == "SATISFIED"
    evidence = verification["targets"][0]["evidence"]
    assert evidence["outcome"] == "PASSED"
    assert evidence["accepted"] is True
    assert evidence["source_execution_authority"] == "none"
    assert evidence["caller_supplied_packet_not_authenticated"] is True
    assert decision["approval_gate"]["required"] is True
    assert decision["approval_gate"]["state"] == "REQUIRED_NOT_GRANTED"
    assert decision["approval_gate"]["execution_ready"] is False
    assert decision["execution_ready"] is False
    assert decision["execution_authority"] == "none"
    assert decision["production_promotion_allowed"] is False
    assert decision["claims_verified"] is False
    assert decision["verification_evidence_authenticity_verified"] is False


def test_decision_rejects_failed_insufficient_over_authorised_and_unbound_evidence():
    plan = clean_plan(verification_target=REPO_TARGET)
    failed = evaluate_plan_decision(
        plan,
        verification_evidence=[candidate_evidence(passed=False, returncode=1)],
        evaluated_at=EVAL,
    )
    assert failed["decision_state"] == "RETURN_FOR_CORRECTION"
    assert failed["independent_verification"]["status"] == "FAILED"
    assert failed["independent_verification"]["targets"][0]["status"] == "FAILED"
    assert (
        "independent_verification_failed:repository_candidate:proposal/athena-test"
        in failed["blockers"]
    )
    assert (
        "correct_failed_independent_verification_checks"
        in failed["correction_actions"]
    )
    assert failed["execution_ready"] is False

    insufficient = evaluate_plan_decision(
        plan,
        verification_evidence=[candidate_evidence(checks=[])],
        evaluated_at=EVAL,
    )
    assert insufficient["decision_state"] == "RETURN_FOR_CORRECTION"
    assert (
        insufficient["independent_verification"]["targets"][0]["evidence"][
            "outcome"
        ]
        == "INSUFFICIENT"
    )

    with pytest.raises(ValueError, match="verification_evidence_authority_invalid"):
        evaluate_plan_decision(
            plan,
            verification_evidence=[candidate_evidence(execution_authority="execute")],
            evaluated_at=EVAL,
        )
    with pytest.raises(ValueError, match="verification_evidence_authority_invalid"):
        evaluate_plan_decision(
            plan,
            verification_evidence=[candidate_evidence(production_merge=True)],
            evaluated_at=EVAL,
        )
    with pytest.raises(
        ValueError, match="verification_evidence_not_bound_to_selected_plan"
    ):
        evaluate_plan_decision(
            plan,
            verification_evidence=[candidate_evidence(branch="proposal/other")],
            evaluated_at=EVAL,
        )
    with pytest.raises(
        ValueError, match="ambiguous_verification_evidence_for_target"
    ):
        evaluate_plan_decision(
            plan,
            verification_evidence=[candidate_evidence(), candidate_evidence()],
            evaluated_at=EVAL,
        )
    with pytest.raises(ValueError, match="plan_selected_option_invalid"):
        evaluate_plan_decision(
            {**plan, "selected_option_id": "opt-risky"},
            evaluated_at=EVAL,
        )


def test_decision_handles_gate_evidence_and_awaiting_promptfoo():
    plan = clean_plan(verification_target=REPO_TARGET)
    awaiting_gate = gate_evidence(
        candidate_evidence(),
        promptfoo_required=True,
        awaiting_promptfoo=True,
        candidate_gate_passed=False,
    )
    awaiting = evaluate_plan_decision(
        plan,
        verification_evidence=[awaiting_gate],
        evaluated_at=EVAL,
    )
    assert awaiting["decision_state"] == "AWAITING_INDEPENDENT_VERIFICATION"
    assert awaiting["independent_verification"]["status"] == "AWAITING_PROMPTFOO"
    assert awaiting["independent_verification"]["targets"][0]["status"] == (
        "AWAITING_PROMPTFOO"
    )
    assert (
        "promptfoo_verification_awaiting:repository_candidate:proposal/athena-test"
        in awaiting["blockers"]
    )

    passed_gate = evaluate_plan_decision(
        plan,
        verification_evidence=[gate_evidence(candidate_evidence())],
        evaluated_at=EVAL,
    )
    assert (
        passed_gate["decision_state"]
        == "INDEPENDENT_EVIDENCE_RECORDED_PENDING_APPROVAL"
    )
    assert passed_gate["approval_gate"]["required"] is True
    assert passed_gate["execution_ready"] is False

    with pytest.raises(ValueError, match="verification_evidence_authority_invalid"):
        evaluate_plan_decision(
            plan,
            verification_evidence=[
                gate_evidence(candidate_evidence(), production_promotion_allowed=True)
            ],
            evaluated_at=EVAL,
        )
    with pytest.raises(
        ValueError,
        match="verification_evidence_(contract_invalid|schema_mismatch)",
    ):
        evaluate_plan_decision(
            plan,
            verification_evidence=[
                {**gate_evidence(candidate_evidence()), "candidate_verification": {}}
            ],
            evaluated_at=EVAL,
        )
    with pytest.raises(ValueError, match="verification_evidence_contract_invalid"):
        evaluate_plan_decision(
            plan,
            verification_evidence=[
                gate_evidence(
                    candidate_evidence(),
                    promptfoo_required=True,
                    awaiting_promptfoo=False,
                    candidate_gate_passed=True,
                )
            ],
            evaluated_at=EVAL,
        )


def test_agentos_candidate_readback_is_visible_but_never_satisfies_verification(monkeypatch):
    target = {
        **REPO_TARGET,
        "agentos_work_id": "work_123",
        "base_branch": "integration",
    }
    plan = clean_plan(verification_target=target)
    normalised = plan["selected_plan"]["steps"][0]["verification_target"]
    assert normalised["agentos_work_id"] == "work_123"
    assert normalised["base_branch"] == "integration"

    fake_readback = {
        "schema_version": "empire.athena.agentos_candidate_evidence.v1",
        "status": "UNAUTHENTICATED_CANDIDATE_READBACK",
        "source_owner": "AgentOS.DepartmentWorkQueue",
        "tenant_id": "tenant-alpha",
        "candidate": {
            "proposal_branch": "proposal/athena-test",
            "base_branch": "integration",
            "allowed_paths": ["empire_os/cognitive_planner.py"],
            "required_tests": ["tests/test_cognitive_planner.py"],
            "candidate_gate_reported_passed": True,
        },
        "trust": {
            "candidate_gate_authenticity_verified": False,
            "worker_identity_verified": False,
            "warden_authorization_verified": False,
            "founder_release_verified": False,
            "production_promotion_allowed": False,
            "learning_acceptance_allowed": False,
        },
        "execution_authority": "none",
    }
    calls = {}

    def readback(repo_root, **kwargs):
        calls["repo_root"] = repo_root
        calls.update(kwargs)
        return fake_readback

    monkeypatch.setattr(
        "empire_os.cognitive_decision.read_agentos_completed_work_evidence",
        readback,
    )
    collection = collect_owner_verification_evidence(
        plan,
        tenant_id="tenant-alpha",
        evaluated_at=EVAL,
    )
    assert calls["work_id"] == "work_123"
    assert calls["expected_tenant_id"] == "tenant-alpha"
    assert calls["expected_proposal_branch"] == "proposal/athena-test"
    assert calls["expected_base_branch"] == "integration"
    assert calls["expected_allowed_paths"] == [
        "empire_os/cognitive_planner.py"
    ]
    assert calls["expected_required_tests"] == [
        "tests/test_cognitive_planner.py"
    ]
    assert collection["readback_count"] == 1
    assert collection["unavailable_count"] == 0
    assert collection["candidate_readbacks"] == [fake_readback]
    target_row = collection["targets"][0]
    assert target_row["collection_status"] == "READ_BACK_UNAUTHENTICATED"
    assert target_row["owner_record_authenticated"] is False
    assert target_row["candidate_gate_authenticity_verified"] is False

    decision = evaluate_plan_decision(
        plan,
        verification_evidence_source="owners",
        owner_verification_evidence=collection,
        evaluated_at=EVAL,
    )
    assert decision["decision_state"] == "AWAITING_INDEPENDENT_VERIFICATION"
    assert decision["independent_verification"]["status"] == "AWAITING_EVIDENCE"
    assert decision["approval_gate"]["state"] == "REQUIRED_NOT_GRANTED"
    assert decision["execution_ready"] is False
    assert decision["execution_authority"] == "none"


def test_agentos_candidate_readback_requires_trusted_tenant_context():
    plan = clean_plan(
        verification_target={
            **REPO_TARGET,
            "agentos_work_id": "work_123",
            "base_branch": "integration",
        }
    )
    collection = collect_owner_verification_evidence(plan, evaluated_at=EVAL)
    assert collection["readback_count"] == 0
    assert collection["unavailable_count"] == 1
    assert collection["candidate_readbacks"] == []
    assert collection["targets"][0]["reason"] == (
        "trusted_tenant_context_unavailable"
    )


def test_decision_binds_completion_task_evidence_from_existing_owner():
    task_key = "task_" + "a" * 24
    plan = clean_plan(
        verification_target={"kind": "completion_task", "task_key": task_key}
    )
    decision_no_evidence = evaluate_plan_decision(plan, evaluated_at=EVAL)
    assert (
        decision_no_evidence["decision_state"]
        == "AWAITING_INDEPENDENT_VERIFICATION"
    )
    request = decision_no_evidence["independent_verification"][
        "verification_requests"
    ][0]
    assert request["required_task_key"] == task_key
    assert "review_task_verification_evidence" in request["handoff_owner"]

    snapshot, evaluated = _verification_snapshot(task_key)
    evidence = review_task_verification_evidence(
        snapshot, task_key=task_key, evaluated_at=evaluated
    )
    assert evidence["schema_version"] == "athena.task-verification-evidence.v1"
    decision = evaluate_plan_decision(
        plan,
        verification_evidence=[evidence],
        evaluated_at=evaluated,
    )
    assert (
        decision["decision_state"]
        == "INDEPENDENT_EVIDENCE_RECORDED_PENDING_APPROVAL"
    )
    target = decision["independent_verification"]["targets"][0]
    assert target["status"] == "SATISFIED"
    assert target["evidence"]["outcome"] == "PASSED_WITH_LIMITATIONS"
    assert any(
        "cryptographic signer" in item
        for item in target["evidence"]["limitations"]
    )
    assert decision["verification_evidence_authenticity_verified"] is False
    assert decision["approval_gate"]["state"] == "REQUIRED_NOT_GRANTED"
    assert decision["execution_ready"] is False

    stale_snapshot, stale_evaluated = _verification_snapshot(
        task_key, job_age_seconds=1800
    )
    stale_evidence = review_task_verification_evidence(
        stale_snapshot, task_key=task_key, evaluated_at=stale_evaluated
    )
    assert stale_evidence["review"]["review_state"] == "HOLD"
    stale_decision = evaluate_plan_decision(
        plan,
        verification_evidence=[stale_evidence],
        evaluated_at=stale_evaluated,
    )
    assert stale_decision["decision_state"] == "RETURN_FOR_CORRECTION"
    assert (
        stale_decision["independent_verification"]["targets"][0]["evidence"][
            "outcome"
        ]
        == "FAILED_OR_HELD"
    )
    assert (
        f"independent_verification_failed:completion_task:{task_key}"
        in stale_decision["blockers"]
    )

    other_key = "task_" + "b" * 24
    other_snapshot, other_evaluated = _verification_snapshot(other_key)
    other_evidence = review_task_verification_evidence(
        other_snapshot, task_key=other_key, evaluated_at=other_evaluated
    )
    with pytest.raises(
        ValueError, match="verification_evidence_not_bound_to_selected_plan"
    ):
        evaluate_plan_decision(
            plan,
            verification_evidence=[other_evidence],
            evaluated_at=other_evaluated,
        )


def test_decision_correction_loop_reaches_pending_approval_after_revision():
    initial_plan = clean_plan(
        options=[make_option(risk_score=None, expected_cost_cents=None, expected_value_cents=None)]
    )
    initial = evaluate_plan_decision(initial_plan, evaluated_at=EVAL)
    assert initial["decision_state"] == "RETURN_FOR_CORRECTION"
    assert "add_second_candidate_plan_option" in initial["correction_actions"]
    assert "add_expected_cost_and_value_estimates" in initial["correction_actions"]

    revised_plan = clean_plan(verification_target=REPO_TARGET)
    awaiting = evaluate_plan_decision(revised_plan, evaluated_at=EVAL)
    assert awaiting["decision_state"] == "AWAITING_INDEPENDENT_VERIFICATION"
    completed = evaluate_plan_decision(
        revised_plan,
        verification_evidence=[candidate_evidence()],
        evaluated_at=EVAL,
    )
    assert (
        completed["decision_state"]
        == "INDEPENDENT_EVIDENCE_RECORDED_PENDING_APPROVAL"
    )
    assert completed["execution_ready"] is False
    assert completed["approval_gate"]["state"] == "REQUIRED_NOT_GRANTED"


def test_cognitive_cycle_exposes_metacognitive_review_and_verification_gate():
    task = make_task()
    plan_options = clean_options(verification_target=REPO_TARGET)
    observations = [
        observation(
            "obs-audio-1", "audio", "moss-audio", "scene:entry",
            "acoustic_event", "glass_breaking", 0.9, "media:audio:1",
        )
    ]
    result = run_cognitive_cycle_preview(
        task,
        plan_options,
        observations=observations,
        granted_capabilities=["evidence.read"],
        evaluated_at=EVAL,
    )
    assert result["plan"]["plan_state"] == "READY_FOR_INDEPENDENT_REVIEW"
    stages = {row["stage"]: row["status"] for row in result["pipeline_stages"]}
    assert stages["metacognitive_review"] == "REVIEW_REQUIRED"
    assert stages["independent_verification"] == "AWAITING_EVIDENCE"
    decision = result["decision"]
    assert decision["schema_version"] == "athena.cognitive_decision.v1"
    assert decision["decision_state"] == "AWAITING_INDEPENDENT_VERIFICATION"
    assert decision["metacognitive_review"]["review_state"] == "REVIEW_REQUIRED"
    assert decision["execution_ready"] is False
    assert decision["execution_authority"] == "none"
    assert result["execution_authority"] == "none"
    assert result["execution_ready"] is False
    assert result["execution_performed"] is False


def _api_client():
    app = FastAPI()
    app.include_router(create_agi_control_router())
    return TestClient(app)


def test_decision_preview_api_is_auditable_and_fails_closed():
    client = _api_client()
    plan_response = client.post(
        "/v1/agi-control/plan/preview",
        json={
            "task_packet": make_task(),
            "options": clean_options(verification_target=REPO_TARGET),
            "granted_capabilities": ["evidence.read"],
            "evaluated_at": EVAL,
        },
    )
    assert plan_response.status_code == 200
    plan = plan_response.json()

    response = client.post(
        "/v1/agi-control/decision/preview",
        json={"plan": plan, "evaluated_at": EVAL},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["schema_version"] == "athena.cognitive_decision.v1"
    assert body["decision_state"] == "AWAITING_INDEPENDENT_VERIFICATION"
    assert body["metacognitive_review"]["review_state"] == "REVIEW_REQUIRED"
    assert body["approval_gate"]["required"] is True
    assert body["approval_gate"]["state"] == "REQUIRED_NOT_GRANTED"
    assert body["execution_authority"] == "none"
    assert body["execution_ready"] is False
    assert body["execution_performed"] is False
    assert body["tasks_scheduled"] is False
    assert body["private_chain_of_thought_persisted"] is False

    passed = client.post(
        "/v1/agi-control/decision/preview",
        json={
            "plan": plan,
            "verification_evidence": [candidate_evidence()],
            "evaluated_at": EVAL,
        },
    )
    assert passed.status_code == 200
    passed_body = passed.json()
    assert (
        passed_body["decision_state"]
        == "INDEPENDENT_EVIDENCE_RECORDED_PENDING_APPROVAL"
    )
    assert passed_body["approval_gate"]["state"] == "REQUIRED_NOT_GRANTED"
    assert passed_body["execution_ready"] is False

    unbound = client.post(
        "/v1/agi-control/decision/preview",
        json={
            "plan": plan,
            "verification_evidence": [candidate_evidence(branch="proposal/other")],
            "evaluated_at": EVAL,
        },
    )
    assert unbound.status_code == 422
    assert unbound.json()["detail"] == (
        "verification_evidence_not_bound_to_selected_plan"
    )

    over_authorised = client.post(
        "/v1/agi-control/decision/preview",
        json={
            "plan": plan,
            "verification_evidence": [
                candidate_evidence(execution_authority="execute")
            ],
            "evaluated_at": EVAL,
        },
    )
    assert over_authorised.status_code == 422
    assert over_authorised.json()["detail"] == (
        "verification_evidence_authority_invalid"
    )

    tampered_plan = client.post(
        "/v1/agi-control/decision/preview",
        json={
            "plan": {**plan, "execution_authority": "execute"},
            "evaluated_at": EVAL,
        },
    )
    assert tampered_plan.status_code == 422
    assert tampered_plan.json()["detail"] == "plan_authority_invalid"


def test_cycle_preview_api_includes_decision_lifecycle_without_execution():
    response = _api_client().post(
        "/v1/agi-control/cognitive-cycle/preview",
        json={
            "task_packet": make_task(),
            "options": clean_options(verification_target=REPO_TARGET),
            "observations": [
                observation(
                    "api-obs-1", "audio", "moss-audio", "scene:entry",
                    "acoustic_event", "glass_breaking", 0.9, "media:audio:1",
                )
            ],
            "granted_capabilities": ["evidence.read"],
            "evaluated_at": EVAL,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["decision"]["schema_version"] == "athena.cognitive_decision.v1"
    assert (
        body["decision"]["decision_state"]
        == "AWAITING_INDEPENDENT_VERIFICATION"
    )
    stage_map = {row["stage"]: row["status"] for row in body["pipeline_stages"]}
    assert stage_map["metacognitive_review"] == "REVIEW_REQUIRED"
    assert stage_map["independent_verification"] == "AWAITING_EVIDENCE"
    assert body["execution_ready"] is False
    assert body["execution_authority"] == "none"
    assert body["execution_performed"] is False
