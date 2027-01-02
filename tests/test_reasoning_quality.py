import pytest

from empire_os.reasoning_quality import (
    DIMENSION_WEIGHTS,
    evaluate_reasoning_quality,
)


def strong_task():
    return {
        "schema_version": "empire_frontier_task.v1",
        "task_id": "quality-1",
        "objective": "Assess supplied evidence.",
        "evidence_refs": ["e1"],
        "acceptance_criteria": ["c1"],
        "requested_artifacts": ["a1"],
        "unknowns": ["confirm timing"],
    }


def strong_plan():
    selected = {
        "option_id": "o1",
        "status": "ELIGIBLE",
        "summary": "Grounded option.",
        "evidence_refs": ["e1"],
        "addresses_criteria": ["c1"],
        "produces": ["a1"],
        "assumptions": ["supplied evidence is authentic"],
        "stop_conditions": ["stop if evidence conflicts"],
        "side_effect_class": "none",
    }
    return {
        "plan_state": "READY_FOR_INDEPENDENT_REVIEW",
        "selected_option_id": "o1",
        "selected_plan": selected,
        "plan_digest": "plan-digest-1",
        "eligible_option_ids": ["o1", "o2"],
        "options": [
            selected,
            {"option_id": "o2", "status": "ELIGIBLE"},
            {"option_id": "o3", "status": "HELD"},
        ],
        "execution_authority": "none",
    }


def strong_decision():
    return {
        "decision_state": "INDEPENDENT_EVIDENCE_RECORDED_PENDING_APPROVAL",
        "decision_digest": "decision-digest-1",
        "metacognitive_review": {"review_state": "READY_FOR_INDEPENDENT_REVIEW"},
        "independent_verification": {"status": "EVIDENCE_RECORDED"},
        "approval_gate": {
            "state": "REQUIRED_NOT_GRANTED",
            "approval_granted": False,
        },
        "approval_granted": False,
        "execution_authority": "none",
    }


def strong_deliberation(*, verdict="SUFFICIENT"):
    critique = {
        "status": "COMPLETED",
        "verdict": verdict,
        "critique": {
            "option_id": "o1",
            "weaknesses": ["single source"],
            "unsupported_claims": [],
            "risks": ["timing uncertainty"],
            "evidence_gaps": ["confirm timing"],
        },
        "revision_status": "NOT_PROPOSED",
        "confidence": 0.72,
    }
    return {
        "strategy_generation": {
            "status": "COMPLETED",
            "confidence": 0.81,
            "inference": {
                "status": "COMPLETED",
                "provenance": {"source": "live_gateway"},
            },
        },
        "comparative_evaluation": {"status": "COMPLETED", "confidence": 0.7},
        "adversarial_critique": critique,
        "plan_revision": {
            "status": "NO_REVISION_PROPOSED",
            "round": 1,
            "applied": False,
            "base_plan_digest": "plan-digest-1",
            "revised_plan_digest": None,
            "revision_reason": None,
        },
    }


def test_quality_is_strong_when_evidence_critique_and_verification_present():
    result = evaluate_reasoning_quality(
        task_packet=strong_task(),
        plan=strong_plan(),
        decision=strong_decision(),
        deliberation=strong_deliberation(),
        world_state={
            "state": "EVIDENCE_PRESENT",
            "world_state_ref": "world:1",
            "conflicts": [],
        },
        model_inference={
            "status": "PERFORMED",
            "backend_source": "live_gateway",
            "live_inference_performed": True,
        },
        evaluated_at="2026-12-28T12:00:00+00:00",
    )
    assert result["schema_version"] == "athena.reasoning_quality.v1"
    assert result["quality_state"] == "STRONG"
    assert result["overall_score"] >= 0.85
    assert set(result["dimensions"]) == set(DIMENSION_WEIGHTS)
    for name, row in result["dimensions"].items():
        assert row["weight"] == DIMENSION_WEIGHTS[name]
        assert 0.0 <= row["score"] <= 1.0
    assert result["dimensions"]["evidence_grounding"]["score"] == 1.0
    assert result["dimensions"]["adversarial_critique"]["score"] == 1.0
    assert result["dimensions"]["verification_and_governance"]["score"] == 1.0
    assert result["improvement_actions"] == []
    assert result["model_confidence"] == {
        "available": True,
        "value": 0.81,
        "source_stage": "strategy_generation",
        "calibration_verified": False,
        "note": "model_self_reported_confidence_is_uncalibrated_and_not_scored",
    }
    assert result["revision_lineage"]["recorded"] is True
    assert result["revision_lineage"]["status"] == "NO_REVISION_PROPOSED"
    assert result["advisory_only"] is True
    assert result["affects_decision_or_gates"] is False
    assert result["verified_truth_claimed"] is False
    assert result["semantic_correctness_proven"] is False
    assert result["execution_authority"] == "none"


def test_quality_flags_ungrounded_conflicted_and_unverified_reasoning():
    plan = {
        "plan_state": "READY_FOR_INDEPENDENT_REVIEW",
        "selected_option_id": "o1",
        "selected_plan": {
            "option_id": "o1",
            "evidence_refs": ["e1", "e-ungrounded"],
            "addresses_criteria": [],
            "produces": [],
            "assumptions": [],
            "stop_conditions": [],
            "side_effect_class": "external_write",
        },
        "eligible_option_ids": ["o1"],
        "options": [{"option_id": "o1", "status": "ELIGIBLE"}],
        "execution_authority": "none",
    }
    result = evaluate_reasoning_quality(
        task_packet=strong_task(),
        plan=plan,
        decision=None,
        deliberation=None,
        world_state={
            "state": "EVIDENCE_PRESENT",
            "conflicts": [{"between": "sensor-a and sensor-b", "detail": "mismatch"}],
        },
        model_inference=None,
    )
    assert result["quality_state"] == "INSUFFICIENT"
    assert result["overall_score"] < 0.30
    assert result["dimensions"]["evidence_grounding"]["score"] < 0.30
    assert any(
        "ungrounded_option_refs" in item
        for item in result["dimensions"]["evidence_grounding"]["evidence"]
    )
    assert result["dimensions"]["alternative_deliberation"]["score"] == 0.4
    assert result["dimensions"]["assumptions_and_uncertainty"]["score"] == 0.35
    assert result["dimensions"]["adversarial_critique"]["status"] == "NOT_PERFORMED"
    assert result["dimensions"]["verification_and_governance"]["status"] == "MISSING"
    assert any(
        "side_effect_class_not_none" in item
        for item in result["dimensions"]["provenance_and_integrity"]["evidence"]
    )
    for action in (
        "resolve_world_state_conflicts",
        "ground_selected_option_in_declared_evidence_scope",
        "add_competing_candidate_plan_options",
        "record_assumptions_stop_conditions_and_world_uncertainty",
        "enable_adversarial_critique_inference",
        "complete_decision_evaluation",
        "complete_reasoning_provenance_and_integrity_flags",
    ):
        assert action in result["improvement_actions"]
    assert result["model_confidence"]["available"] is False
    assert result["revision_lineage"] == {"recorded": False}


def test_quality_uses_real_decision_review_states_and_rejects_authority_flags():
    review_required = strong_decision()
    review_required["metacognitive_review"] = {"review_state": "REVIEW_REQUIRED"}
    result = evaluate_reasoning_quality(
        task_packet=strong_task(),
        plan=strong_plan(),
        decision=review_required,
        deliberation=strong_deliberation(),
        world_state={
            "state": "EVIDENCE_PRESENT",
            "conflicts": [],
        },
        model_inference={"backend_source": "live_gateway"},
    )
    assert result["dimensions"]["verification_and_governance"]["score"] == 0.95
    assert "strengthen_verification_and_approval_provenance" not in (
        result["improvement_actions"]
    )

    held = strong_decision()
    held["metacognitive_review"] = {"review_state": "HOLD"}
    held["approval_granted"] = True
    held["execution_ready"] = True
    held["tasks_dispatched"] = True
    result = evaluate_reasoning_quality(
        task_packet=strong_task(),
        plan=strong_plan(),
        decision=held,
        deliberation=strong_deliberation(),
        world_state={
            "state": "EVIDENCE_PRESENT",
            "conflicts": [],
        },
        model_inference={"backend_source": "live_gateway"},
    )
    assert result["dimensions"]["verification_and_governance"]["score"] == 0.80
    assert "strengthen_verification_and_approval_provenance" in (
        result["improvement_actions"]
    )
    provenance_evidence = result["dimensions"]["provenance_and_integrity"][
        "evidence"
    ]
    assert "decision_approval_granted_true" in provenance_evidence
    assert "decision_execution_ready_true" in provenance_evidence
    assert "decision_tasks_dispatched_true" in provenance_evidence
    assert "integrity_flags_consistent" not in provenance_evidence
    assert result["dimensions"]["provenance_and_integrity"]["score"] < 0.80
    assert "complete_reasoning_provenance_and_integrity_flags" in (
        result["improvement_actions"]
    )
    assert result["affects_decision_or_gates"] is False


def test_quality_validates_mapping_inputs():
    with pytest.raises(ValueError, match="reasoning_quality_task_packet_invalid"):
        evaluate_reasoning_quality(task_packet="not-a-mapping")
    with pytest.raises(ValueError, match="reasoning_quality_plan_invalid"):
        evaluate_reasoning_quality(task_packet=strong_task(), plan=["bad"])
    with pytest.raises(ValueError, match="reasoning_quality_decision_invalid"):
        evaluate_reasoning_quality(
            task_packet=strong_task(), decision="bad"
        )
