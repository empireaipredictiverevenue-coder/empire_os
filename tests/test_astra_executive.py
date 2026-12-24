from empire_os.astra_executive import (
    build_executive_snapshot,
    build_world_state,
    derive_goals,
    build_ventureforge_profile,
)

from empire_os.departments import default_departments


def status(*, unavailable=(), stale=()):
    return {
        "available_component_count": 10,
        "unavailable_components": list(unavailable),
        "stale_components": list(stale),
    }


def pulse(*, revenue=0, blocker="buyer_conversation"):
    return {
        "pulse_state": "conversation_blocked",
        "highest_priority_blocker": blocker,
        "recognized_revenue_truth": {
            "recognized_revenue_cents": revenue,
            "realized_gp_cents": 0,
        },
    }


def routes():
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


def quant_review():
    return {
        "available_decision_packet_count": 0,
        "unavailable_decision_packet_count": 2,
        "missing_field_counts": {
            "probability_success": 2,
            "time_to_revenue_days": 1,
        },
        "items": [],
    }


def nba():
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


def test_world_state_preserves_revenue_truth_and_routes():
    world = build_world_state(
        predictive_status=status(),
        evidence_routes=routes(),
        next_best_action=nba(),
        revenue_pulse=pulse(),
    )
    assert world["recognized_revenue_cents"] == 0
    assert world["revenue_blocker"] == "buyer_conversation"
    assert len(world["automatic_internal_evidence_routes"]) == 1
    assert world["execution_authority"] == "none"


def test_goals_keep_verified_revenue_as_permanent_north_star():
    world = build_world_state(
        predictive_status=status(),
        evidence_routes=routes(),
        next_best_action=nba(),
        revenue_pulse=pulse(),
    )
    goals = derive_goals(world)
    assert goals[0].key == "maximize_verified_revenue"
    assert goals[0].priority == 100
    assert any(
        goal.key == "advance_first_verified_revenue"
        for goal in goals
    )
    assert any(
        goal.key == "complete_opportunity_evidence"
        for goal in goals
    )
    assert world["revenue_north_star"] == {
        "objective": "maximize_verified_revenue",
        "first_milestone_gbp": 10_000,
        "scale_milestone_gbp": 100_000,
        "enterprise_upside": "uncapped",
        "terminal_target": None,
        "truth_rule": "recognized_revenue_only",
    }


def test_missing_truth_is_prerequisite_without_replacing_revenue_north_star():
    predictive = status(unavailable=("source_health",))
    world = build_world_state(
        predictive_status=predictive,
        evidence_routes=routes(),
        next_best_action=nba(),
        revenue_pulse=pulse(),
    )
    goals = derive_goals(world)
    assert goals[0].key == "maximize_verified_revenue"
    truth_goal = next(
        goal for goal in goals
        if goal.key == "restore_operating_truth"
    )
    assert truth_goal.priority == 99

    result = build_executive_snapshot(
        predictive_status=predictive,
        evidence_routes=routes(),
        next_best_action=nba(),
        revenue_pulse=pulse(),
    )
    assert result["primary_goal"]["key"] == "maximize_verified_revenue"
    assert result["plan"][0]["action"] == "refresh_predictive_cloud_truth"
    assert result["plan"][0]["goal_key"] == "restore_operating_truth"


def test_executive_delegates_to_existing_components_with_memory_scope():
    result = build_executive_snapshot(
        predictive_status=status(),
        evidence_routes=routes(),
        next_best_action=nba(),
        revenue_pulse=pulse(),
    )
    components = {
        row["target_component"] for row in result["plan"]
    }
    assert "identity_enrichment" in components
    assert "fulfilment_readiness" in components
    assert result["plan_step_count"] >= 2
    assert result["external_execution_performed"] is False
    assert result["execution_authority"] == "none"
    for row in result["plan"]:
        assert row["memory_query"]["retrieval_only"] is True
        assert row["intelligence_request"]["resolve_via"] == (
            "intelligence_router"
        )
        assert row["intelligence_request"]["provider_pinned"] is False
        assert row["intelligence_request"]["model_pinned"] is False
        assert row["intelligence_request"][
            "authority_must_not_expand"
        ] is True
        assert row["success_condition"]


def test_astra_plan_carries_only_unambiguous_btmi_role_scope():
    result = build_executive_snapshot(
        predictive_status=status(),
        evidence_routes=routes(),
        next_best_action=nba(),
        revenue_pulse=pulse(),
    )
    identity = next(
        row for row in result["plan"]
        if row["target_component"] == "identity_enrichment"
    )
    assert identity["btmi_role_binding"] == {
        "status": "UNIQUE_DECLARED_SCOPE_MATCH",
        "department_key": "business_transformation_managed_intelligence",
        "role": "business_diagnostics",
        "allowed_components": [
            "opportunity_factory", "identity_enrichment", "revenue_pulse",
        ],
        "operating_mode": "OBSERVE",
        "execution_authority": "none",
        "worker_instance_proven": False,
        "credentials_proven": False,
    }

    fulfilment = next(
        row for row in result["plan"]
        if row["target_component"] == "fulfilment_readiness"
    )
    assert fulfilment["btmi_role_binding"]["status"] == "AMBIGUOUS_ROLE_SCOPE"
    assert fulfilment["btmi_role_binding"]["role"] is None
    assert set(fulfilment["btmi_role_binding"]["candidate_roles"]) == {
        "transformation_programme", "managed_services", "service_quality",
    }
    assert all(
        row["btmi_role_binding"] is None
        for row in result["plan"]
        if "business_transformation_managed_intelligence"
        not in row["department_keys"]
    )


def test_founder_gate_next_action_is_never_auto_dispatch_eligible():
    gated = nba()
    gated["actions"][0] = {
        **gated["actions"][0],
        "recommended_action": "payment_review",
        "founder_gate_required": True,
    }
    result = build_executive_snapshot(
        predictive_status=status(),
        evidence_routes={},
        next_best_action=gated,
        revenue_pulse=pulse(),
    )
    payment = next(
        row for row in result["plan"]
        if row["action"] == "payment_review"
    )
    assert payment["authority"] == "founder_gate"
    assert payment["auto_dispatch_eligible"] is False
    assert payment["founder_gate_required"] is True


def test_executive_plan_steps_have_department_ownership():
    result = build_executive_snapshot(
        predictive_status=status(),
        evidence_routes=routes(),
        next_best_action=nba(),
        revenue_pulse=pulse(),
    )
    assert result["department_count"] > 5
    assert result["departments_in_plan"]
    for row in result["plan"]:
        assert row["department_keys"]


def test_executive_routes_missing_quant_inputs_to_data_quant_department():
    result = build_executive_snapshot(
        predictive_status=status(),
        evidence_routes={},
        next_best_action={"actions": []},
        revenue_pulse=pulse(),
        quant_review=quant_review(),
    )
    quant_steps = [
        row for row in result["plan"]
        if row["action"].startswith("resolve_quant_input:")
    ]
    assert quant_steps
    probability = next(
        row for row in quant_steps
        if row["action"] == "resolve_quant_input:probability_success"
    )
    assert probability["target_component"] == "predictive_intelligence"
    assert "data_quant" in probability["department_keys"]
    assert probability["authority"] == "observe"
    assert probability["auto_dispatch_eligible"] is True
    goal_keys = {row["key"] for row in result["goals"]}
    assert "complete_quantitative_evidence" in goal_keys


def test_ventureforge_profile_is_native_to_existing_agent_workforce():
    profile = build_ventureforge_profile()
    assert profile["agent_id"] == "empire_ventureforge"
    assert profile["profile_status"] == "DEFINED_NOT_ACTIVATED"
    assert profile["operating_principles"]["one_validated_opportunity_at_a_time"] is True
    assert profile["existing_orchestration"]["coordinator"] == "astra_executive"
    expected_departments = default_departments()
    expected_count = len(expected_departments)
    assert expected_count >= 15
    assert profile["existing_orchestration"]["department_count"] == expected_count
    assert profile["existing_orchestration"]["department_keys"] == sorted(
        department.key for department in expected_departments
    )
    assert profile["existing_orchestration"]["new_worker_registered"] is False
    assert profile["existing_orchestration"]["new_orchestrator_created"] is False


def test_ai_agency_is_one_ventureforge_business_model_not_a_separate_agent():
    profile = build_ventureforge_profile()
    agency = profile["agency_model"]
    assert agency["key"] == "ai_powered_agency"
    assert agency["position"] == "one_business_model_within_ventureforge"
    assert agency["is_default_business_model"] is False
    assert agency["is_separate_agent"] is False
    assert agency["is_separate_platform"] is False
    assert agency["selection_requires_verified_buyer_demand"] is True
    assert agency["selection_requires_unit_economics"] is True
    assert agency["delivery_owner_department_key"] == (
        "business_transformation_managed_intelligence"
    )


def test_ventureforge_profile_preserves_model_and_authority_gates():
    profile = build_ventureforge_profile()
    assert profile["model_strategy"]["provider_pinned"] is False
    assert profile["model_strategy"]["model_pinned"] is False
    assert profile["model_strategy"]["qwen4_future_candidate"] is True
    assert profile["model_strategy"]["grok_integration"] is False
    assert profile["runtime_readiness"]["active"] is False
    assert profile["runtime_readiness"]["managed_worker_identity_verified"] is False
    assert profile["external_execution_performed"] is False
    assert profile["commercial_authority"] == "none"
    assert profile["payment_authority"] == "none"
    assert profile["execution_authority"] == "none"


def test_executive_snapshot_exposes_ventureforge_profile_without_activation():
    result = build_executive_snapshot(
        predictive_status=status(),
        evidence_routes=routes(),
        next_best_action=nba(),
        revenue_pulse=pulse(),
    )
    assert result["ventureforge_profile"]["agent_id"] == "empire_ventureforge"
    assert result["ventureforge_profile"]["runtime_readiness"]["active"] is False
    assert result["execution_authority"] == "none"
