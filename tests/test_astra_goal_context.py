import json

import pytest
from fastapi import HTTPException

import empire_os.astra_goal_context as astra_goal_context
from empire_os.agi_control_api import (
    DeliberativePlanRequest,
    create_agi_control_router,
)
from empire_os.agi_control_plane import build_frontier_task_packet
from empire_os.astra_executive import build_executive_snapshot
from empire_os.astra_goal_context import (
    ASTRA_EXECUTIVE_EVIDENCE_REF,
    ASTRA_EXECUTIVE_SCHEMA,
    SCHEMA_VERSION,
    build_astra_goal_context,
    context_grounding_refs,
    load_astra_goal_context,
)
from empire_os.cognitive_engine import run_cognitive_engine
from empire_os.cognitive_planner import (
    build_deliberative_plan,
    run_cognitive_cycle_preview,
)


EVAL = "2026-12-28T12:00:00Z"
PRIMARY_GOAL = "maximize_verified_revenue"


def astra_status(*, unavailable=(), stale=()):
    return {
        "available_component_count": 10,
        "unavailable_components": list(unavailable),
        "stale_components": list(stale),
    }


def astra_pulse(*, revenue=0, blocker="buyer_conversation"):
    return {
        "pulse_state": "conversation_blocked",
        "highest_priority_blocker": blocker,
        "recognized_revenue_truth": {
            "recognized_revenue_cents": revenue,
            "realized_gp_cents": 0,
        },
    }


def astra_routes():
    return {
        "opportunity_count": 1,
        "stage_counts": {"QUALIFY": 1},
        "items": [{
            "opportunity_key": "market:roofing:denver",
            "opportunity_class": "market_research",
            "lifecycle": {
                "current_stage": "QUALIFY",
                "next_stage": "VALIDATE",
            },
            "routes": [{
                "blocker": "fulfilment_readiness_normalized_score_required",
                "capability": "commercial_product_catalog_and_fulfilment",
                "action": "resolve_verified_fulfilment_cost_capacity_and_runbook",
                "mode": "internal_analysis",
                "automatic_internal_work": True,
            }],
        }],
    }


def astra_quant_review():
    return {
        "available_decision_packet_count": 0,
        "unavailable_decision_packet_count": 2,
        "missing_field_counts": {
            "probability_success": 2,
            "time_to_revenue_days": 1,
        },
        "items": [],
    }


def astra_nba():
    return {
        "founder_gate_count": 0,
        "waiting_external_count": 0,
        "outreach_authorized": False,
        "payment_authorized": False,
        "actions": [{
            "entity_id": "company:1",
            "company_name": "Example Co",
            "recommended_action": "verify_decision_maker",
            "reason": "ready but decision-maker unresolved",
            "founder_gate_required": False,
            "waiting_external": False,
            "evidence": {"ready_observed": True},
        }],
    }


def astra_snapshot(*, revenue=0):
    return build_executive_snapshot(
        predictive_status=astra_status(),
        evidence_routes=astra_routes(),
        next_best_action=astra_nba(),
        revenue_pulse=astra_pulse(revenue=revenue),
        quant_review=astra_quant_review(),
    )


def write_snapshot(root, snapshot):
    path = root / "runtime/astra/executive_latest.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(snapshot, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return path


def make_task(**overrides):
    kwargs = {
        "task_id": "athena-astra-1",
        "objective": "Assess supplied evidence and plan a bounded revenue report.",
        "problem_statement": "Create a safe next-step plan from supplied evidence.",
        "task_mode": "analysis",
        "problem_source": "mixed",
        "domain_hints": ["revenue", "verification"],
        "evidence_refs": ["evidence:brief:1"],
        "constraints": ["no external escalation"],
        "acceptance_criteria": ["grounded assessment"],
        "requested_artifacts": ["assessment report"],
        "input_modalities": ["text"],
        "output_modalities": ["text"],
    }
    kwargs.update(overrides)
    return build_frontier_task_packet(**kwargs)


def make_option(
    option_id="opt-review",
    *,
    supports_goal_keys=None,
    evidence_refs=None,
):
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
        "evidence_refs": (
            ["evidence:brief:1"] if evidence_refs is None else evidence_refs
        ),
        "addresses_criteria": ["grounded assessment"],
        "produces": ["assessment report"],
        "required_world_conditions": [],
        "steps": [{
            "step_id": "s1",
            "description": "Review supplied evidence and draft the report.",
            "depends_on": [],
            "required_capabilities": ["evidence.read"],
            "evidence_refs": ["evidence:brief:1"],
            "produces": ["assessment report"],
        }],
    }
    if supports_goal_keys is not None:
        base["supports_goal_keys"] = supports_goal_keys
    return base


def plan_kwargs(**overrides):
    kwargs = {
        "granted_capabilities": ["evidence.read"],
        "evaluated_at": EVAL,
        "astra_goal_source": "owners",
    }
    kwargs.update(overrides)
    return kwargs


def test_astra_goal_context_builds_from_real_astra_executive_snapshot():
    snapshot = astra_snapshot(revenue=0)
    assert snapshot["schema_version"] == ASTRA_EXECUTIVE_SCHEMA
    context = build_astra_goal_context(snapshot)
    assert context["schema_version"] == SCHEMA_VERSION
    assert context["status"] == "AVAILABLE"
    assert context["source_owner"] == "empire_os.astra_executive"
    assert context["primary_goal"]["key"] == PRIMARY_GOAL
    assert context["primary_goal"]["priority"] == 100
    assert context["goal_count"] == len(context["goals"])
    assert context["goal_count"] >= 2
    assert context["world_state"]["recognized_revenue_cents"] == 0
    assert context["world_state"]["revenue_state_known"] is True
    assert context["world_state"]["revenue_blocker"] == "buyer_conversation"
    assert context["world_state"]["opportunity_count"] == 1
    assert context["world_state"]["founder_gate_count"] == 0
    assert ASTRA_EXECUTIVE_EVIDENCE_REF in context["evidence_refs"]
    assert "runtime:revenue_pulse" in context["evidence_refs"]
    assert context["owner_schema_validated"] is True
    assert context["read_only"] is True
    assert context["evidence_authenticity_verified"] is False
    assert context["authority_transferred"] is False
    assert context["execution_authority"] == "none"
    assert context["snapshot_digest"]
    assert context_grounding_refs(context) == context["evidence_refs"]


def test_astra_goal_context_preserves_unknown_revenue_truth():
    snapshot = build_executive_snapshot(
        predictive_status=astra_status(),
        evidence_routes=astra_routes(),
        next_best_action=astra_nba(),
        revenue_pulse={"highest_priority_blocker": "no_truth"},
        quant_review=astra_quant_review(),
    )
    context = build_astra_goal_context(snapshot)
    world = context["world_state"]
    assert world["revenue_state_known"] is False
    assert world["recognized_revenue_cents"] is None
    assert world["realized_gp_cents"] is None
    assert world["revenue_blocker"] == "no_truth"
    assert context["status"] == "AVAILABLE"


def test_load_astra_goal_context_reads_owner_file_without_mutation(tmp_path):
    snapshot = astra_snapshot()
    path = write_snapshot(tmp_path, snapshot)
    before = path.read_bytes()
    context = load_astra_goal_context(root=tmp_path)
    assert context["status"] == "AVAILABLE"
    assert context["source_ref"].startswith(
        "runtime/astra/executive_latest.json#sha256:"
    )
    assert context["primary_goal"]["key"] == PRIMARY_GOAL
    assert context["world_state"]["opportunity_stage_counts"] == {"QUALIFY": 1}
    assert path.read_bytes() == before


def test_load_astra_goal_context_fails_closed_for_missing_corrupt_tampered(tmp_path):
    missing = load_astra_goal_context(root=tmp_path / "missing")
    assert missing["status"] == "UNAVAILABLE"
    assert missing["failure_reason"] == "astra_executive_snapshot_unavailable"
    assert missing["goals"] == []
    assert missing["world_state"] is None
    assert missing["execution_authority"] == "none"
    assert context_grounding_refs(missing) == []

    corrupt_root = tmp_path / "corrupt"
    path = corrupt_root / "runtime/astra/executive_latest.json"
    path.parent.mkdir(parents=True)
    path.write_text("{not-json", encoding="utf-8")
    corrupt = load_astra_goal_context(root=corrupt_root)
    assert corrupt["status"] == "INVALID_HOLD"
    assert corrupt["failure_reason"] == "astra_executive_snapshot_invalid_json"
    assert corrupt["goals"] == []
    assert corrupt["owner_schema_validated"] is False

    tampered = astra_snapshot()
    tampered["execution_authority"] = "execute"
    tampered_root = tmp_path / "tampered"
    write_snapshot(tampered_root, tampered)
    rejected = load_astra_goal_context(root=tampered_root)
    assert rejected["status"] == "INVALID_HOLD"
    assert rejected["failure_reason"] == "astra_snapshot_authority_invalid"
    assert rejected["goals"] == []
    assert rejected["world_state"] is None


def test_build_astra_goal_context_rejects_invalid_schema_goal_and_world():
    snapshot = astra_snapshot()

    bad = dict(snapshot)
    bad["schema_version"] = "empire.astra.executive.v1"
    with pytest.raises(ValueError, match="astra_snapshot_schema_mismatch"):
        build_astra_goal_context(bad)

    bad = dict(snapshot)
    bad["commercial_authority"] = "execute"
    with pytest.raises(ValueError, match="astra_snapshot_authority_invalid"):
        build_astra_goal_context(bad)

    bad = dict(snapshot)
    bad["primary_goal"] = dict(snapshot["primary_goal"], key="other_goal")
    with pytest.raises(ValueError, match="astra_primary_goal_mismatch"):
        build_astra_goal_context(bad)

    bad = dict(snapshot)
    bad["goals"] = [dict(snapshot["goals"][0]), dict(snapshot["goals"][0])]
    with pytest.raises(ValueError, match="astra_goal_key_duplicate"):
        build_astra_goal_context(bad)

    bad = dict(snapshot)
    bad["goals"] = []
    with pytest.raises(ValueError, match="astra_goals_required"):
        build_astra_goal_context(bad)

    bad = dict(snapshot)
    bad_world = dict(snapshot["world_state"])
    bad_world["revenue_state_known"] = True
    bad_world["recognized_revenue_cents"] = None
    bad["world_state"] = bad_world
    with pytest.raises(
        ValueError, match="astra_world_state_revenue_truth_inconsistent"
    ):
        build_astra_goal_context(bad)

    bad = dict(snapshot)
    bad_world = dict(snapshot["world_state"])
    bad_world["execution_authority"] = "execute"
    bad["world_state"] = bad_world
    with pytest.raises(ValueError, match="astra_world_state_authority_invalid"):
        build_astra_goal_context(bad)


def test_planner_binds_options_to_primary_astra_goal_and_world_evidence(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(astra_goal_context, "REPO_ROOT", tmp_path)
    path = write_snapshot(tmp_path, astra_snapshot())
    option = make_option(
        supports_goal_keys=[PRIMARY_GOAL],
        evidence_refs=["evidence:brief:1", "runtime:revenue_pulse"],
    )
    plan = build_deliberative_plan(make_task(), [option], **plan_kwargs())
    assert plan["plan_state"] == "READY_FOR_INDEPENDENT_REVIEW"
    assert plan["selected_option_id"] == "opt-review"
    assert plan["astra_goal_source"] == "owners"
    trace = plan["astra_goal_context_trace"]
    assert trace["status"] == "AVAILABLE"
    assert trace["primary_goal_key"] == PRIMARY_GOAL
    assert trace["owner_schema_validated"] is True
    assert trace["authority_transferred"] is False
    assert plan["astra_goal_context"]["primary_goal"]["key"] == PRIMARY_GOAL
    alignment = plan["selected_astra_goal_alignment"]
    assert alignment["status"] == "PRIMARY_GOAL_SUPPORTED"
    assert alignment["primary_goal_supported"] is True
    assert alignment["unknown_goal_keys"] == []
    assert ASTRA_EXECUTIVE_EVIDENCE_REF in plan["grounding_evidence_refs"]
    assert "runtime:revenue_pulse" in plan["grounding_evidence_refs"]
    assert plan["execution_authority"] == "none"
    assert plan["execution_ready"] is False
    assert plan["evidence_authenticity_verified"] is False

    unsupported = build_deliberative_plan(
        make_task(), [make_option()], **plan_kwargs()
    )
    assert unsupported["plan_state"] == "HELD"
    assert unsupported["selected_option_id"] is None
    assert (
        f"astra_primary_goal_not_supported:{PRIMARY_GOAL}"
        in unsupported["options"][0]["blockers"]
    )
    assert (
        "align_option_with_primary_astra_goal"
        in unsupported["next_evidence_steps"]
    )
    assert unsupported["astra_goal_context_trace"]["status"] == "AVAILABLE"

    unknown_goal = build_deliberative_plan(
        make_task(),
        [make_option(supports_goal_keys=[PRIMARY_GOAL, "not_a_real_goal"])],
        **plan_kwargs(),
    )
    assert unknown_goal["plan_state"] == "HELD"
    assert (
        "astra_goal_key_not_declared:not_a_real_goal"
        in unknown_goal["options"][0]["blockers"]
    )
    assert (
        "use_declared_astra_goal_keys"
        in unknown_goal["next_evidence_steps"]
    )

    first_digest = plan["plan_digest"]
    write_snapshot(tmp_path, astra_snapshot(revenue=250))
    changed = build_deliberative_plan(make_task(), [option], **plan_kwargs())
    assert changed["plan_state"] == "READY_FOR_INDEPENDENT_REVIEW"
    assert changed["astra_goal_context"]["world_state"][
        "recognized_revenue_cents"
    ] == 250
    assert changed["astra_goal_context"]["snapshot_digest"] != (
        plan["astra_goal_context"]["snapshot_digest"]
    )
    assert changed["plan_digest"] != first_digest
    assert path.exists()


def test_planner_holds_when_astra_owner_snapshot_unavailable_or_invalid(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(astra_goal_context, "REPO_ROOT", tmp_path)
    option = make_option(supports_goal_keys=[PRIMARY_GOAL])

    missing = build_deliberative_plan(make_task(), [option], **plan_kwargs())
    assert missing["plan_state"] == "HELD"
    assert missing["selected_option_id"] is None
    assert (
        "astra_goal_context_not_available:unavailable:"
        "astra_executive_snapshot_unavailable"
        in missing["options"][0]["blockers"]
    )
    assert missing["astra_goal_context"]["status"] == "UNAVAILABLE"
    assert missing["astra_goal_context"]["goals"] == []
    assert "astra_goal_context_unavailable" in missing["unknowns"]
    assert (
        "refresh_astra_executive_snapshot_or_retain_held_state"
        in missing["next_evidence_steps"]
    )
    assert missing["execution_authority"] == "none"

    corrupt_root = tmp_path / "corrupt"
    path = corrupt_root / "runtime/astra/executive_latest.json"
    path.parent.mkdir(parents=True)
    path.write_text("{broken", encoding="utf-8")
    monkeypatch.setattr(astra_goal_context, "REPO_ROOT", corrupt_root)
    invalid = build_deliberative_plan(make_task(), [option], **plan_kwargs())
    assert invalid["plan_state"] == "HELD"
    assert invalid["astra_goal_context"]["status"] == "INVALID_HOLD"
    assert (
        "astra_goal_context_not_available:invalid_hold:"
        "astra_executive_snapshot_invalid_json"
        in invalid["options"][0]["blockers"]
    )
    assert "astra_goal_context_invalid_hold" in invalid["unknowns"]


def test_planner_rejects_unknown_astra_source_and_preserves_default(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(astra_goal_context, "REPO_ROOT", tmp_path)
    write_snapshot(tmp_path, astra_snapshot())

    with pytest.raises(ValueError, match="unsupported_astra_goal_source"):
        build_deliberative_plan(
            make_task(),
            [make_option()],
            **plan_kwargs(astra_goal_source="other"),
        )

    baseline = build_deliberative_plan(
        make_task(),
        [make_option(supports_goal_keys=[PRIMARY_GOAL])],
        **plan_kwargs(astra_goal_source="none"),
    )
    explicit_default = build_deliberative_plan(
        make_task(),
        [make_option(supports_goal_keys=[PRIMARY_GOAL])],
        granted_capabilities=["evidence.read"],
        evaluated_at=EVAL,
    )
    assert baseline["plan_state"] == "READY_FOR_INDEPENDENT_REVIEW"
    assert baseline["astra_goal_source"] == "none"
    assert baseline["astra_goal_context"] is None
    assert baseline["astra_goal_context_trace"] is None
    assert baseline["selected_astra_goal_alignment"]["status"] == (
        "NOT_EVALUATED"
    )
    assert baseline["selected_astra_goal_alignment"]["primary_goal_key"] is None
    assert baseline["selected_astra_goal_alignment"][
        "primary_goal_supported"
    ] is False
    assert baseline["options"][0]["astra_goal_alignment"]["status"] == (
        "NOT_EVALUATED"
    )
    assert baseline["plan_digest"] == explicit_default["plan_digest"]


def test_cycle_and_engine_propagate_astra_context_without_authority(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(astra_goal_context, "REPO_ROOT", tmp_path)
    write_snapshot(tmp_path, astra_snapshot())
    task = make_task()
    option = make_option(supports_goal_keys=[PRIMARY_GOAL])
    option_alt = make_option(
        "opt-alt",
        supports_goal_keys=[PRIMARY_GOAL],
    )
    option_alt["risk_score"] = 0.4
    option_alt["expected_cost_cents"] = 200

    cycle = run_cognitive_cycle_preview(
        task,
        [option, option_alt],
        granted_capabilities=["evidence.read"],
        evaluated_at=EVAL,
        astra_goal_source="owners",
    )
    assert cycle["plan"]["plan_state"] == "READY_FOR_INDEPENDENT_REVIEW"
    assert cycle["astra_goal_source"] == "owners"
    assert cycle["astra_goal_context"]["status"] == "AVAILABLE"
    assert cycle["astra_goal_context_trace"]["primary_goal_key"] == PRIMARY_GOAL
    assert cycle["execution_authority"] == "none"
    assert cycle["execution_ready"] is False

    record = run_cognitive_engine(
        task_packet=task,
        options=[option, option_alt],
        granted_capabilities=["evidence.read"],
        memory_source="query_only",
        astra_goal_source="owners",
        evaluated_at=EVAL,
    )
    assert record["status"] == "AWAITING_INDEPENDENT_VERIFICATION"
    assert record["astra_goal_source"] == "owners"
    assert record["astra_goal_context"]["status"] == "AVAILABLE"
    assert record["astra_goal_context_trace"]["primary_goal_key"] == (
        PRIMARY_GOAL
    )
    stages = {row["stage"]: row for row in record["stages"]}
    assert stages["planning"]["astra_goal_context_status"] == "AVAILABLE"
    assert stages["planning"]["astra_primary_goal_key"] == PRIMARY_GOAL
    assert "astra_goal_context.load_astra_goal_context" in (
        record["capabilities_used"]
    )
    boundaries = record["capability_boundaries"]
    assert boundaries["astra_goal_context_adapter_enabled"] is True
    assert boundaries["astra_goal_context_available"] is True
    assert boundaries["execution_authority"] == "none"
    assert record["execution_authority"] == "none"
    assert record["execution_ready"] is False
    assert record["execution_performed"] is False
    assert record["tasks_scheduled"] is False
    assert record["evidence_authenticity_verified"] is False

    path = tmp_path / "runtime/astra/executive_latest.json"
    path.unlink()
    unavailable = run_cognitive_engine(
        task_packet=task,
        options=[option, option_alt],
        granted_capabilities=["evidence.read"],
        memory_source="query_only",
        astra_goal_source="owners",
        evaluated_at=EVAL,
    )
    assert unavailable["status"] == "RETURN_FOR_CORRECTION"
    assert unavailable["plan"]["plan_state"] == "HELD"
    assert unavailable["astra_goal_context"]["status"] == "UNAVAILABLE"
    assert any(
        row["code"] == "astra_goal_context_unavailable"
        for row in unavailable["attention_required"]
    )
    assert unavailable["capability_boundaries"][
        "astra_goal_context_available"
    ] is False
    assert unavailable["execution_authority"] == "none"


def test_api_plan_preview_and_goal_context_route(tmp_path, monkeypatch):
    monkeypatch.setattr(astra_goal_context, "REPO_ROOT", tmp_path)
    write_snapshot(tmp_path, astra_snapshot())
    router = create_agi_control_router()
    routes = {
        route.path: route
        for route in router.routes
        if hasattr(route, "endpoint")
    }

    preview = routes["/v1/agi-control/astra/goal-context/preview"].endpoint()
    assert preview["status"] == "AVAILABLE"
    assert preview["primary_goal"]["key"] == PRIMARY_GOAL
    assert preview["execution_authority"] == "none"

    request = DeliberativePlanRequest(
        task_packet=make_task(),
        options=[make_option(supports_goal_keys=[PRIMARY_GOAL])],
        granted_capabilities=["evidence.read"],
        evaluated_at=EVAL,
        astra_goal_source="owners",
    )
    plan = routes["/v1/agi-control/plan/preview"].endpoint(request)
    assert plan["plan_state"] == "READY_FOR_INDEPENDENT_REVIEW"
    assert plan["astra_goal_source"] == "owners"
    assert plan["astra_goal_context_trace"]["status"] == "AVAILABLE"
    assert plan["execution_authority"] == "none"

    invalid = DeliberativePlanRequest(
        task_packet=make_task(),
        options=[make_option(supports_goal_keys=[PRIMARY_GOAL])],
        granted_capabilities=["evidence.read"],
        evaluated_at=EVAL,
        astra_goal_source="other",
    )
    with pytest.raises(HTTPException) as exc:
        routes["/v1/agi-control/plan/preview"].endpoint(invalid)
    assert exc.value.status_code == 422
    assert "unsupported_astra_goal_source" in str(exc.value.detail)
