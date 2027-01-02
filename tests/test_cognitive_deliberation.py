import json

from empire_os.agi_control_plane import build_frontier_task_packet
from empire_os.cognitive_deliberation import (
    CRITIQUE_SCHEMA_NAME,
    EVALUATION_SCHEMA_NAME,
    STRATEGY_SCHEMA_NAME,
    critique_and_revise,
    evaluate_options,
    generate_strategies,
)
from empire_os.cognitive_planner import build_deliberative_plan
from empire_os.intelligence_context import (
    build_intelligence_context,
    render_intelligence_context,
)
from empire_os.model_inference import ModelInferenceService


def make_task(**overrides):
    kwargs = {
        "task_id": "athena-deliberation-1",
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
    }
    kwargs.update(overrides)
    return build_frontier_task_packet(**kwargs)


def grounded_option(option_id, *, risk=0.3, **overrides):
    base = {
        "option_id": option_id,
        "summary": "Review grounded evidence and prepare an assessment report.",
        "rationale": "Uses only grounded evidence in reversible internal steps.",
        "reversible": True,
        "risk_score": risk,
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
    base.update(overrides)
    return base


class ScriptedBackend:
    backend_id = "deliberation_scripted_fixture"
    source = "test_fixture"

    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    def complete(self, request, *, min_context_tokens, trace_id):
        self.calls.append(request)
        response = self.responses[request.schema_name]
        content = response if isinstance(response, str) else json.dumps(response)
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


def make_plan(task):
    options = [
        grounded_option("opt-a", risk=0.2),
        grounded_option("opt-b", risk=0.4),
    ]
    return build_deliberative_plan(
        task,
        options,
        granted_capabilities=["evidence.read"],
        evaluated_at="2026-12-28T12:00:00Z",
    )


def test_context_assembly_prioritises_and_truncates_with_provenance():
    task = make_task()
    world_state = {
        "schema_version": "athena.cognitive_world_state.v1",
        "generated_at": "2026-12-28T12:00:00+00:00",
        "source_evaluated_at": "2026-12-28T12:00:00+00:00",
        "world_state_ref": "athena.cognitive_world_state.v1:t1",
        "state": "EVIDENCE_PRESENT",
        "entities": [{
            "entity_ref": "asset:alpha",
            "claims": [{
                "subject_ref": "asset:alpha",
                "predicate": "status",
                "value": "nominal",
                "support_score": 0.8,
                "independent_source_count": 1,
                "epistemic_status": "SUPPORTED_HYPOTHESIS",
                "evidence_refs": ["evidence:brief:1"],
            }],
        }],
        "conflicts": [{
            "subject_ref": "asset:alpha",
            "predicate": "owner",
            "evidence_refs": ["evidence:brief:1"],
        }],
    }
    memory_retrieval = {
        "schema_version": "athena.memory_retrieval.v1",
        "retrieved_at": "2026-12-28T12:00:00+00:00",
        "tenant_id": "tenant-alpha",
        "tenant_filter_applied": True,
        "retrieval_only": True,
        "items": [{
            "owner": "economic_memory",
            "memory_type": "episodic",
            "ref": "episode:1",
            "tenant_id": "tenant-alpha",
            "evidence_authenticity_verified": False,
            "metadata": {"action": "prepare_report", "status": "done"},
        }],
    }
    context = build_intelligence_context(
        task,
        world_state=world_state,
        memory_retrieval=memory_retrieval,
        max_chars=4000,
    )
    sections = {row["section"]: row for row in context["sections"]}
    assert sections["objective"]["trust_level"] == "TASK_SUPPLIED"
    assert any(
        "objective:" in item for item in sections["objective"]["items"]
    )
    assert sections["evidence_scope"]["trust_level"] == "REFERENCE_ONLY"
    assert sections["world_beliefs"]["trust_level"] == "SUPPORTED_HYPOTHESIS"
    belief_text = " ".join(sections["world_beliefs"]["items"])
    assert "epistemic_status=SUPPORTED_HYPOTHESIS" in belief_text
    assert "not_verified_truth=true" in belief_text
    assert sections["world_conflicts"]["trust_level"] == "UNRESOLVED_CONFLICT"
    assert context["contradictions"] == [
        {"subject_ref": "asset:alpha", "predicate": "owner"}
    ]
    assert sections["memory_items"]["trust_level"] == "UNVERIFIED_MEMORY_ITEM"
    memory_text = " ".join(sections["memory_items"]["items"])
    assert "evidence_authenticity_verified=false" in memory_text
    assert "retrieved_items_are_verified_facts=false" in memory_text
    assert context["world_state_hypotheses_are_verified_truth"] is False
    assert context["retrieved_memory_items_are_verified_facts"] is False
    assert context["evidence_authenticity_verified"] is False
    assert context["execution_authority"] == "none"
    assert context["persistence_performed"] is False
    rendered = render_intelligence_context(context)
    assert "[SECTION world_beliefs" in rendered
    assert "unverified historical records" in rendered

    small = build_intelligence_context(
        task,
        world_state=world_state,
        memory_retrieval=memory_retrieval,
        max_chars=512,
    )
    assert small["truncated"] is True
    assert small["omitted_item_count"] > 0
    assert sum(
        len(item) + 3
        for section in small["sections"]
        for item in section["items"]
    ) <= 512
    assert small["sections"][0]["section"] == "objective"
    assert any(
        section["items"]
        for section in small["sections"]
        if section["section"] == "objective"
    )


def test_generate_strategies_accepts_valid_and_rejects_malformed_options():
    task = make_task()
    context = build_intelligence_context(task)
    payload = {
        "hypotheses": [
            {
                "hypothesis_id": "hyp-1",
                "statement": "Supplied audio is consistent with a nominal asset.",
                "evidence_refs": ["media:audio:1"],
                "confidence": 0.6,
                "falsifiers": ["audio reports a fault"],
            },
            "not-an-object",
        ],
        "options": [
            grounded_option("gen-a"),
            grounded_option("gen-a"),
            grounded_option("caller-1"),
            {"option_id": "gen-bad", "summary": "bad", "steps": []},
            grounded_option("gen-b", risk=0.5),
            grounded_option("gen-c", risk=0.7),
        ],
        "assumptions": ["supplied evidence is authentic for preview purposes"],
        "missing_information": ["independent confirmation"],
        "confidence": 0.7,
    }
    backend = ScriptedBackend({STRATEGY_SCHEMA_NAME: payload})
    service = ModelInferenceService(backend=backend)
    record = generate_strategies(
        service,
        task_packet=task,
        context=context,
        granted_capabilities=["evidence.read"],
        reserved_option_ids=["caller-1"],
        max_options=2,
    )
    assert record["status"] == "COMPLETED"
    assert record["model_generated"] is True
    assert record["model_output_is_unverified"] is True
    assert record["advisory_only"] is True
    assert record["execution_authority"] == "none"
    assert [row["option_id"] for row in record["options"]] == ["gen-a", "gen-b"]
    assert record["options"][0]["dependency_order"] == ["s1", "s2"]
    assert len(record["hypotheses"]) == 1
    assert record["hypotheses"][0]["epistemic_status"] == (
        "MODEL_HYPOTHESIS_UNVERIFIED"
    )
    assert record["hypotheses"][0]["verified"] is False
    assert record["rejected_hypothesis_count"] == 1
    reasons = [row["reason"] for row in record["rejected_options"]]
    assert record["rejected_option_count"] == 4
    assert reasons.count("duplicate_or_reserved_option_id") == 2
    assert "option_limit_exceeded" in reasons
    assert any(reason.startswith("planner_validation_failed") for reason in reasons)
    assert record["missing_information"] == ["independent confirmation"]
    assert backend.calls[0].schema_name == STRATEGY_SCHEMA_NAME
    assert "Declarable capabilities" in backend.calls[0].messages[0]["content"]
    prompt_text = backend.calls[0].messages[0]["content"]
    assert "unverified scope identifiers" in prompt_text
    assert "world_state_not_supplied" in prompt_text
    assert "All world-state entries are supported hypotheses" in prompt_text


def test_generate_strategies_returns_explicit_inference_failure():
    task = make_task()
    context = build_intelligence_context(task)

    class FailingBackend:
        backend_id = "failing_fixture"
        source = "test_fixture"

        def complete(self, request, *, min_context_tokens, trace_id):
            raise RuntimeError("HTTP 503 Service Unavailable")

    service = ModelInferenceService(backend=FailingBackend())
    record = generate_strategies(
        service,
        task_packet=task,
        context=context,
        granted_capabilities=["evidence.read"],
    )
    assert record["status"] == "UNAVAILABLE"
    assert record["failure_class"] == "provider_unavailable"
    assert record["options"] == []
    assert record["hypotheses"] == []
    assert record["inference"]["status"] == "UNAVAILABLE"
    assert record["execution_authority"] == "none"


def test_evaluate_options_filters_unknown_advice_and_is_advisory():
    task = make_task()
    context = build_intelligence_context(task)
    plan = make_plan(task)
    payload = {
        "evaluations": [
            {
                "option_id": "opt-a",
                "strengths": ["lower risk"],
                "weaknesses": ["single source"],
                "evidence_alignment": "uses provided evidence refs",
                "recommended": True,
                "confidence": 0.6,
            },
            {
                "option_id": "invented-option",
                "strengths": [],
                "weaknesses": [],
                "evidence_alignment": "",
                "recommended": True,
                "confidence": 0.1,
            },
        ],
        "contradictions": [
            {"between": "opt-a and world state", "detail": "asset state unconfirmed"},
            "unstructured contradiction",
        ],
        "preferred_option_id": "invented-option",
        "confidence": 0.7,
        "unresolved_questions": ["confirm asset status"],
    }
    backend = ScriptedBackend({EVALUATION_SCHEMA_NAME: payload})
    record = evaluate_options(
        ModelInferenceService(backend=backend),
        task_packet=task,
        plan=plan,
        context=context,
        memory_retrieval=plan["memory_retrieval"],
    )
    assert record["status"] == "COMPLETED"
    assert record["advisory_only"] is True
    assert record["overrides_planner_selection"] is False
    assert record["planner_selected_option_id"] == "opt-a"
    assert [row["option_id"] for row in record["evaluations"]] == ["opt-a"]
    assert record["dropped_evaluations"] == 1
    assert record["preferred_option_id"] is None
    assert record["preferred_option_advisory_note"] == "preferred_option_unknown"
    assert len(record["contradictions"]) == 2
    assert record["contradictions"][0]["between"] == "opt-a and world state"
    assert record["confidence"] == 0.7
    assert record["execution_authority"] == "none"
    assert backend.calls[0].schema_name == EVALUATION_SCHEMA_NAME


def test_critique_validates_target_and_revision_contract():
    task = make_task()
    context = build_intelligence_context(task)
    plan = make_plan(task)

    wrong_target = ScriptedBackend({
        CRITIQUE_SCHEMA_NAME: {
            "critique": {
                "option_id": "opt-b",
                "weaknesses": ["x"],
                "unsupported_claims": [],
                "risks": [],
                "evidence_gaps": [],
                "verdict": "SUFFICIENT",
            },
            "revised_option": None,
            "confidence": 0.5,
        }
    })
    first = critique_and_revise(
        ModelInferenceService(backend=wrong_target),
        task_packet=task,
        plan=plan,
        comparative={"status": "COMPLETED"},
        context=context,
        reserved_option_ids=["opt-a", "opt-b"],
    )
    assert first["status"] == "INVALID_OUTPUT"
    assert first["failure_class"] == "critique_target_mismatch"
    assert first["critique"] is None
    assert first["revised_option"] is None

    invalid_revision = ScriptedBackend({
        CRITIQUE_SCHEMA_NAME: {
            "critique": {
                "option_id": "opt-a",
                "weaknesses": ["single evidence source"],
                "unsupported_claims": [],
                "risks": ["evidence conflict"],
                "evidence_gaps": ["independent confirmation"],
                "verdict": "REVISE",
            },
            "revised_option": {
                "option_id": "opt-a-revised",
                "summary": "Incomplete revision.",
                "steps": [],
            },
            "confidence": 0.6,
        }
    })
    second = critique_and_revise(
        ModelInferenceService(backend=invalid_revision),
        task_packet=task,
        plan=plan,
        comparative={"status": "COMPLETED"},
        context=context,
        reserved_option_ids=["opt-a", "opt-b"],
    )
    assert second["status"] == "INVALID_OUTPUT"
    assert second["failure_class"] == "revision_rejected"
    assert second["revision_status"] == "REJECTED"
    assert second["revision_reason"].startswith("planner_validation_failed")
    assert second["critique"]["verdict"] == "REVISE"
    assert second["revised_option"] is None

    valid_revision = ScriptedBackend({
        CRITIQUE_SCHEMA_NAME: {
            "critique": {
                "option_id": "opt-a",
                "weaknesses": ["single evidence source"],
                "unsupported_claims": [],
                "risks": ["evidence conflict"],
                "evidence_gaps": ["independent confirmation"],
                "verdict": "REVISE",
            },
            "revised_option": grounded_option("opt-a-revised", risk=0.1),
            "confidence": 0.6,
        }
    })
    third = critique_and_revise(
        ModelInferenceService(backend=valid_revision),
        task_packet=task,
        plan=plan,
        comparative={"status": "COMPLETED"},
        context=context,
        reserved_option_ids=["opt-a", "opt-b"],
    )
    assert third["status"] == "COMPLETED"
    assert third["verdict"] == "REVISE"
    assert third["revision_status"] == "VALIDATED"
    assert third["revised_option"]["option_id"] == "opt-a-revised"
    assert third["critique"]["evidence_gaps"] == ["independent confirmation"]
    assert third["advisory_only"] is True
    assert third["execution_authority"] == "none"

    collision = ScriptedBackend({
        CRITIQUE_SCHEMA_NAME: {
            "critique": {
                "option_id": "opt-a",
                "weaknesses": ["single evidence source"],
                "unsupported_claims": [],
                "risks": [],
                "evidence_gaps": [],
                "verdict": "REVISE",
            },
            "revised_option": grounded_option("opt-a", risk=0.1),
            "confidence": 0.6,
        }
    })
    fourth = critique_and_revise(
        ModelInferenceService(backend=collision),
        task_packet=task,
        plan=plan,
        comparative={"status": "COMPLETED"},
        context=context,
        reserved_option_ids=["opt-a", "opt-b"],
    )
    assert fourth["status"] == "INVALID_OUTPUT"
    assert fourth["failure_class"] == "revision_rejected"
    assert fourth["revision_reason"] == (
        "revision_option_id_collides_with_existing_option"
    )
