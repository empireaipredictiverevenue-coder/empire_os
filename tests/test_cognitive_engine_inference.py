import json

from empire_os.agi_control_plane import build_frontier_task_packet
from empire_os.cognitive_deliberation import (
    CRITIQUE_SCHEMA_NAME,
    EVALUATION_SCHEMA_NAME,
    STRATEGY_SCHEMA_NAME,
)
from empire_os.cognitive_engine import run_cognitive_engine
from empire_os.model_inference import ModelInferenceService

EVAL = "2026-12-28T12:00:00Z"


def make_task(**overrides):
    kwargs = {
        "task_id": "athena-engine-inference-1",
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


def grounded_option(option_id, *, risk=0.3, value=1000, cost=100):
    return {
        "option_id": option_id,
        "summary": "Review grounded evidence and prepare an assessment report.",
        "rationale": "Uses only grounded evidence in reversible internal steps.",
        "reversible": True,
        "risk_score": risk,
        "expected_value_cents": value,
        "expected_cost_cents": cost,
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
                "description": "Review supplied evidence.",
                "depends_on": [],
                "required_capabilities": ["evidence.read"],
                "evidence_refs": ["media:audio:1"],
                "produces": [],
                "side_effect_class": "none",
            },
            {
                "step_id": "s2",
                "description": "Prepare the assessment report.",
                "depends_on": ["s1"],
                "required_capabilities": ["evidence.read"],
                "evidence_refs": ["evidence:brief:1"],
                "produces": ["assessment report"],
                "side_effect_class": "none",
            },
        ],
    }


def observation():
    return {
        "observation_id": "obs:engine:inference:1",
        "modality": "text",
        "source_id": "brief:1",
        "subject_ref": "asset:alpha",
        "predicate": "status",
        "value": "nominal",
        "confidence": 0.8,
        "observed_at": EVAL,
        "evidence_ref": "evidence:brief:1",
    }


def strategy_payload(options, *, missing_information=None):
    return {
        "hypotheses": [{
            "hypothesis_id": "hyp-1",
            "statement": "Supplied audio is consistent with a nominal asset.",
            "evidence_refs": ["media:audio:1"],
            "confidence": 0.6,
            "falsifiers": ["audio reports a fault"],
        }],
        "options": options,
        "assumptions": ["supplied evidence is authentic for preview purposes"],
        "missing_information": missing_information or ["independent confirmation"],
        "confidence": 0.7,
    }


def evaluation_payload(option_ids, *, preferred):
    return {
        "evaluations": [
            {
                "option_id": option_id,
                "strengths": ["grounded in supplied evidence"],
                "weaknesses": ["single evidence source"],
                "evidence_alignment": "uses provided evidence references",
                "recommended": option_id == preferred,
                "confidence": 0.6,
            }
            for option_id in option_ids
        ],
        "contradictions": [],
        "preferred_option_id": preferred,
        "confidence": 0.7,
        "unresolved_questions": ["confirm asset status"],
    }


def critique_payload(target_option_id, *, revised_option, verdict="REVISE"):
    return {
        "critique": {
            "option_id": target_option_id,
            "weaknesses": ["single evidence source"],
            "unsupported_claims": [],
            "risks": ["evidence conflict"],
            "evidence_gaps": ["independent confirmation"],
            "verdict": verdict,
        },
        "revised_option": revised_option,
        "confidence": 0.65,
    }


def unavailable(_request):
    return RuntimeError("HTTP Error 503: Service Unavailable")


class DeliberationFixtureBackend:
    """Deterministic test fixture; never a production or live provider."""

    backend_id = "engine_deliberation_fixture"
    source = "test_fixture"

    def __init__(
        self,
        *,
        strategy=None,
        evaluation=None,
        critique=None,
        fail=None,
    ):
        self.responses = {
            STRATEGY_SCHEMA_NAME: strategy,
            EVALUATION_SCHEMA_NAME: evaluation,
            CRITIQUE_SCHEMA_NAME: critique,
        }
        self.fail = fail
        self.calls = []

    def complete(self, request, *, min_context_tokens, trace_id):
        self.calls.append({
            "request": request,
            "min_context_tokens": min_context_tokens,
            "trace_id": trace_id,
        })
        if self.fail is not None:
            error = self.fail(request)
            if error is not None:
                raise error
        value = self.responses.get(request.schema_name)
        if value is None:
            raise RuntimeError(f"unexpected_schema:{request.schema_name}")
        content = value if isinstance(value, str) else json.dumps(value)
        return {
            "content": content,
            "provider": "fixture-provider",
            "model": "fixture-reasoner",
            "model_id": "fixture:reasoner",
            "model_version": "fixture-1",
            "route": "ROUTE_REASONING",
            "backend_attempts": 1,
            "fallback_count": 0,
            "degraded": False,
        }


def assert_no_authority(record):
    assert record["execution_authority"] == "none"
    for flag in (
        "execution_ready",
        "execution_performed",
        "tasks_dispatched",
        "tasks_scheduled",
        "memory_write_performed",
        "persistence_performed",
        "external_actions_performed",
        "raw_media_persisted",
        "private_chain_of_thought_persisted",
        "specialist_availability_authenticated",
        "evidence_authenticity_verified",
        "approval_granted",
        "policy_mutation",
        "permission_expansion",
        "production_promotion_allowed",
    ):
        assert record[flag] is False, flag


def test_engine_model_backed_deliberation_generates_evaluates_revises_and_decides():
    backend = DeliberationFixtureBackend(
        strategy=strategy_payload([
            grounded_option("gen-opt-a", risk=0.3),
            grounded_option("gen-opt-b", risk=0.5),
        ]),
        evaluation=evaluation_payload(
            ["gen-opt-a", "gen-opt-b"], preferred="gen-opt-a"
        ),
        critique=critique_payload(
            "gen-opt-a",
            revised_option=grounded_option("gen-opt-revised", risk=0.1),
        ),
    )
    service = ModelInferenceService(backend=backend)
    record = run_cognitive_engine(
        task_packet=make_task(),
        observations=[observation()],
        granted_capabilities=["evidence.read"],
        memory_source="owners",
        memory_tenant_id="tenant-alpha",
        inference_service=service,
        evaluated_at=EVAL,
    )
    assert record["status"] == "AWAITING_INDEPENDENT_VERIFICATION"
    assert record["decision"]["decision_state"] == (
        "AWAITING_INDEPENDENT_VERIFICATION"
    )
    assert record["plan"]["plan_state"] == "READY_FOR_INDEPENDENT_REVIEW"
    assert record["plan"]["selected_option_id"] == "gen-opt-revised"
    assert record["model_inference_performed"] is True
    stages = {row["stage"]: row for row in record["stages"]}
    assert stages["intelligence_context_assembly"]["status"] == "COMPLETED"
    assert stages["hypothesis_generation"]["status"] == "COMPLETED"
    assert stages["hypothesis_generation"]["hypothesis_count"] == 1
    assert stages["hypothesis_generation"]["unverified"] is True
    assert stages["strategy_generation"]["status"] == "COMPLETED"
    assert stages["strategy_generation"]["option_count"] == 2
    assert stages["strategy_generation"]["unverified"] is True
    assert stages["comparative_evaluation"]["status"] == "COMPLETED"
    assert stages["comparative_evaluation"]["advisory_only"] is True
    assert stages["adversarial_critique"]["status"] == "COMPLETED"
    assert stages["adversarial_critique"]["verdict"] == "REVISE"
    assert stages["planning_revision"]["status"] == "REVISION_APPLIED"
    assert stages["planning_revision"]["applied"] is True
    assert stages["planning"]["selected_option_id"] == "gen-opt-revised"
    assert stages["planning"]["revision_round"] == 1

    deliberation = record["deliberation"]
    assert deliberation["schema_version"] == "athena.cognitive_deliberation.v1"
    assert deliberation["advisory_only"] is True
    assert deliberation["model_output_is_unverified"] is True
    strategy = deliberation["strategy_generation"]
    assert [row["option_id"] for row in strategy["options"]] == [
        "gen-opt-a", "gen-opt-b",
    ]
    assert strategy["hypotheses"][0]["epistemic_status"] == (
        "MODEL_HYPOTHESIS_UNVERIFIED"
    )
    assert strategy["missing_information"] == ["independent confirmation"]
    comparative = deliberation["comparative_evaluation"]
    assert comparative["advisory_only"] is True
    assert comparative["overrides_planner_selection"] is False
    assert comparative["preferred_option_id"] == "gen-opt-a"
    assert comparative["agrees_with_planner_selection"] is True
    critique = deliberation["adversarial_critique"]
    assert critique["verdict"] == "REVISE"
    assert critique["revision_status"] == "VALIDATED"
    assert critique["critique"]["evidence_gaps"] == ["independent confirmation"]
    revision = deliberation["plan_revision"]
    assert revision["applied"] is True
    assert revision["status"] == "REVISION_APPLIED"
    assert revision["base_selected_option_id"] == "gen-opt-a"
    assert revision["revised_selected_option_id"] == "gen-opt-revised"
    assert revision["base_plan_digest"] != revision["revised_plan_digest"]
    assert revision["planner_validated"] is True

    inference = record["model_inference"]
    assert inference["status"] == "PERFORMED"
    assert inference["backend_source"] == "test_fixture"
    assert inference["test_fixture_used"] is True
    assert inference["live_inference_performed"] is False
    assert inference["call_count"] == 3
    assert [call["stage"] for call in inference["calls"]] == [
        "strategy_generation",
        "comparative_evaluation",
        "adversarial_critique",
    ]
    for call in inference["calls"]:
        assert call["status"] == "COMPLETED"
        assert call["provider"] == "fixture-provider"
        assert call["model_id"] == "fixture:reasoner"
        assert call["model_version"] == "fixture-1"
        assert call["attempt_count"] == 1
        assert call["backend_source"] == "test_fixture"
    assert inference["service_health"]["status"] == "healthy"

    context = record["intelligence_context"]
    sections = {row["section"]: row for row in context["sections"]}
    assert sections["objective"]["trust_level"] == "TASK_SUPPLIED"
    assert sections["world_beliefs"]["trust_level"] == "SUPPORTED_HYPOTHESIS"
    assert "epistemic_status=SUPPORTED_HYPOTHESIS" in " ".join(
        sections["world_beliefs"]["items"]
    )
    assert context["world_state_hypotheses_are_verified_truth"] is False
    assert context["retrieved_memory_items_are_verified_facts"] is False
    assert context["execution_authority"] == "none"
    first_prompt = backend.calls[0]["request"].messages[0]["content"]
    assert "objective:" in first_prompt
    assert "trust=SUPPORTED_HYPOTHESIS" in first_prompt
    assert backend.calls[0]["request"].messages[-1]["content"].startswith(
        "Return one JSON object only."
    )
    assert backend.calls[0]["min_context_tokens"] > 0
    assert "model_inference.ModelInferenceService" in record["capabilities_used"]
    assert "cognitive_deliberation.evaluate_options" in record["capabilities_used"]
    assert "cognitive_deliberation.critique_and_revise" in (
        record["capabilities_used"]
    )
    boundaries = record["capability_boundaries"]
    assert boundaries["model_inference_connected"] is True
    assert boundaries["model_inference_performed"] is True
    assert boundaries["model_inference_source"] == "test_fixture"
    assert boundaries["execution_authority"] == "none"
    assert_no_authority(record)


def test_engine_degrades_safely_when_inference_unavailable_with_caller_options():
    backend = DeliberationFixtureBackend(fail=unavailable)
    service = ModelInferenceService(backend=backend)
    record = run_cognitive_engine(
        task_packet=make_task(),
        options=[
            grounded_option("opt-review", risk=0.2),
            grounded_option("opt-alt", risk=0.4),
        ],
        granted_capabilities=["evidence.read"],
        inference_service=service,
        evaluated_at=EVAL,
    )
    assert record["status"] == "AWAITING_INDEPENDENT_VERIFICATION"
    assert record["decision"]["decision_state"] == (
        "AWAITING_INDEPENDENT_VERIFICATION"
    )
    assert record["plan"]["selected_option_id"] == "opt-review"
    assert record["model_inference_performed"] is True
    stages = {row["stage"]: row["status"] for row in record["stages"]}
    assert stages["strategy_generation"] == "UNAVAILABLE"
    assert stages["hypothesis_generation"] == "UNAVAILABLE"
    assert stages["option_deliberation"] == "COMPLETED"
    assert stages["planning"] == "READY_FOR_INDEPENDENT_REVIEW"
    assert stages["comparative_evaluation"] == "DEGRADED:UNAVAILABLE"
    assert stages["adversarial_critique"] == "DEGRADED:UNAVAILABLE"
    assert stages["planning_revision"] == "SKIPPED_CRITIQUE_NOT_COMPLETED"
    inference = record["model_inference"]
    assert inference["call_count"] == 3
    assert all(
        call["status"] == "UNAVAILABLE"
        and call["failure_class"] == "provider_unavailable"
        for call in inference["calls"]
    )
    assert record["deliberation"]["plan_revision"] is None
    codes = {row["code"] for row in record["attention_required"]}
    assert "model_inference_unavailable" in codes
    assert "comparative_evaluation_degraded" in codes
    assert "adversarial_critique_degraded" in codes
    assert record["execution_authority"] == "none"
    assert_no_authority(record)


def test_engine_returns_awaiting_input_for_failed_or_invalid_generation():
    backend = DeliberationFixtureBackend(fail=unavailable)
    service = ModelInferenceService(backend=backend)
    unavailable_record = run_cognitive_engine(
        task_packet=make_task(),
        inference_service=service,
        evaluated_at=EVAL,
    )
    assert unavailable_record["status"] == "AWAITING_INPUT"
    assert unavailable_record["plan"] is None
    assert unavailable_record["decision"] is None
    stages = {
        row["stage"]: row["status"] for row in unavailable_record["stages"]
    }
    assert stages["strategy_generation"] == "UNAVAILABLE"
    assert stages["hypothesis_generation"] == "UNAVAILABLE"
    assert stages["option_deliberation"] == "AWAITING_INPUT"
    assert unavailable_record["next_required_inputs"][0]["input"] == "options"
    assert unavailable_record["next_required_inputs"][0]["reason"] == (
        "model_inference_failed_and_no_options"
    )
    codes = {row["code"] for row in unavailable_record["attention_required"]}
    assert "model_inference_unavailable" in codes
    assert "missing_candidate_options" in codes
    assert unavailable_record["model_inference"]["call_count"] == 1
    assert unavailable_record["model_inference_performed"] is True
    assert unavailable_record["continuation_state"]["task_packet"]["task_id"] == (
        "athena-engine-inference-1"
    )
    assert_no_authority(unavailable_record)

    invalid_backend = DeliberationFixtureBackend(strategy="not json at all")
    invalid_service = ModelInferenceService(backend=invalid_backend)
    invalid_record = run_cognitive_engine(
        task_packet=make_task(),
        inference_service=invalid_service,
        evaluated_at=EVAL,
    )
    assert invalid_record["status"] == "AWAITING_INPUT"
    invalid_stages = {
        row["stage"]: row["status"] for row in invalid_record["stages"]
    }
    assert invalid_stages["strategy_generation"] == "INVALID_OUTPUT"
    assert invalid_record["next_required_inputs"][0]["reason"] == (
        "model_inference_failed_and_no_options"
    )
    invalid_codes = {
        row["code"] for row in invalid_record["attention_required"]
    }
    assert "model_inference_invalid_output" in invalid_codes
    assert invalid_record["model_inference"]["calls"][0]["attempt_count"] == 2
    assert invalid_service.metrics()["structured_retries"] == 1
    assert len(invalid_backend.calls) == 2
    assert_no_authority(invalid_record)


def test_engine_keeps_planner_selection_for_weaker_revision_and_advisory_gap():
    backend = DeliberationFixtureBackend(
        strategy=strategy_payload([
            grounded_option("gen-opt-a", risk=0.3),
            grounded_option("gen-opt-b", risk=0.5),
        ]),
        evaluation=evaluation_payload(
            ["gen-opt-a", "gen-opt-b"], preferred="gen-opt-b"
        ),
        critique=critique_payload(
            "gen-opt-a",
            revised_option=grounded_option("gen-opt-worse", risk=0.9),
        ),
    )
    service = ModelInferenceService(backend=backend)
    record = run_cognitive_engine(
        task_packet=make_task(),
        granted_capabilities=["evidence.read"],
        inference_service=service,
        evaluated_at=EVAL,
    )
    assert record["status"] == "AWAITING_INDEPENDENT_VERIFICATION"
    assert record["plan"]["selected_option_id"] == "gen-opt-a"
    revision = record["deliberation"]["plan_revision"]
    assert revision["status"] == "REVISION_NOT_SELECTED"
    assert revision["applied"] is False
    assert revision["revised_option_id"] == "gen-opt-worse"
    assert revision["planner_validated"] is True
    assert revision["base_plan_digest"] == record["plan"]["plan_digest"]
    comparative = record["deliberation"]["comparative_evaluation"]
    assert comparative["preferred_option_id"] == "gen-opt-b"
    assert comparative["agrees_with_planner_selection"] is False
    assert comparative["overrides_planner_selection"] is False
    stages = {row["stage"]: row["status"] for row in record["stages"]}
    assert stages["planning_revision"] == "REVISION_NOT_SELECTED"
    codes = {row["code"] for row in record["attention_required"]}
    assert "proposed_revision_not_selected_by_planner" in codes
    assert "model_evaluation_differs_from_planner_selection" in codes
    assert "model_reported_missing_information" in codes
    assert_no_authority(record)


def test_engine_rejects_invalid_revised_option_and_holds_provenance():
    backend = DeliberationFixtureBackend(
        strategy=strategy_payload([
            grounded_option("gen-opt-a", risk=0.3),
            grounded_option("gen-opt-b", risk=0.5),
        ]),
        evaluation=evaluation_payload(
            ["gen-opt-a", "gen-opt-b"], preferred="gen-opt-a"
        ),
        critique=critique_payload(
            "gen-opt-a",
            revised_option={
                "option_id": "gen-opt-bad",
                "summary": "Incomplete revision.",
                "steps": [],
            },
        ),
    )
    service = ModelInferenceService(backend=backend)
    record = run_cognitive_engine(
        task_packet=make_task(),
        granted_capabilities=["evidence.read"],
        inference_service=service,
        evaluated_at=EVAL,
    )
    assert record["status"] == "AWAITING_INDEPENDENT_VERIFICATION"
    assert record["plan"]["selected_option_id"] == "gen-opt-a"
    critique = record["deliberation"]["adversarial_critique"]
    assert critique["status"] == "INVALID_OUTPUT"
    assert critique["failure_class"] == "revision_rejected"
    assert critique["revision_status"] == "REJECTED"
    assert critique["critique"]["verdict"] == "REVISE"
    assert critique["revised_option"] is None
    revision = record["deliberation"]["plan_revision"]
    assert revision["status"] == "REVISION_REJECTED"
    assert revision["applied"] is False
    assert revision["planner_validated"] is False
    assert revision["revision_reason"].startswith("planner_validation_failed")
    stages = {row["stage"]: row["status"] for row in record["stages"]}
    assert stages["adversarial_critique"] == "DEGRADED:INVALID_OUTPUT"
    assert stages["planning_revision"] == "REVISION_REJECTED"
    codes = {row["code"] for row in record["attention_required"]}
    assert "proposed_revision_rejected_by_planner" in codes
    assert "adversarial_critique_degraded" in codes
    assert_no_authority(record)


def test_engine_records_strong_reasoning_quality_without_changing_authority():
    backend = DeliberationFixtureBackend(
        strategy=strategy_payload([
            grounded_option("gen-opt-a", risk=0.3),
            grounded_option("gen-opt-b", risk=0.5),
        ]),
        evaluation=evaluation_payload(
            ["gen-opt-a", "gen-opt-b"], preferred="gen-opt-a"
        ),
        critique=critique_payload(
            "gen-opt-a",
            revised_option=grounded_option("gen-opt-revised", risk=0.1),
        ),
    )
    service = ModelInferenceService(backend=backend)
    record = run_cognitive_engine(
        task_packet=make_task(),
        observations=[observation()],
        granted_capabilities=["evidence.read"],
        inference_service=service,
        evaluated_at=EVAL,
    )
    assert record["decision"]["decision_state"] == (
        "AWAITING_INDEPENDENT_VERIFICATION"
    )
    quality = record["reasoning_quality"]
    assert quality["schema_version"] == "athena.reasoning_quality.v1"
    assert quality["quality_state"] == "STRONG"
    assert quality["dimensions"]["evidence_grounding"]["score"] == 1.0
    assert quality["dimensions"]["adversarial_critique"]["score"] == 1.0
    assert quality["revision_lineage"]["recorded"] is True
    assert quality["revision_lineage"]["status"] == "REVISION_APPLIED"
    assert quality["model_confidence"]["available"] is True
    assert quality["model_confidence"]["calibration_verified"] is False
    assert quality["advisory_only"] is True
    assert quality["affects_decision_or_gates"] is False
    assert quality["semantic_correctness_proven"] is False
    assert quality["execution_authority"] == "none"
    stages = {row["stage"]: row for row in record["stages"]}
    assert stages["reasoning_quality_evaluation"]["status"] == "STRONG"
    assert stages["reasoning_quality_evaluation"]["advisory_only"] is True
    assert "reasoning_quality.evaluate_reasoning_quality" in (
        record["capabilities_used"]
    )
    assert "reasoning_quality_low" not in {
        row["code"] for row in record["attention_required"]
    }
    assert_no_authority(record)


def test_engine_reports_quality_gap_when_inference_not_supplied():
    record = run_cognitive_engine(
        task_packet=make_task(),
        options=[
            grounded_option("opt-a", risk=0.2),
            grounded_option("opt-b", risk=0.4),
        ],
        granted_capabilities=["evidence.read"],
        observations=[observation()],
        evaluated_at=EVAL,
    )
    assert record["decision"]["decision_state"] == (
        "AWAITING_INDEPENDENT_VERIFICATION"
    )
    quality = record["reasoning_quality"]
    assert quality["quality_state"] == "MODERATE"
    assert quality["dimensions"]["adversarial_critique"]["status"] == (
        "NOT_PERFORMED"
    )
    assert "enable_adversarial_critique_inference" in (
        quality["improvement_actions"]
    )
    assert quality["affects_decision_or_gates"] is False
    assert quality["revision_lineage"] == {"recorded": False}
    assert record["decision"]["decision_state"] == (
        "AWAITING_INDEPENDENT_VERIFICATION"
    )
    assert_no_authority(record)
