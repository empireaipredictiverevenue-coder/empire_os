from empire_os.agi_orchestrator import build_agi_orchestration_packet


def _base_kwargs():
    return {
        "task_id": "agi-task-1",
        "goal": "Maximize verified revenue safely",
        "world_state_ref": "world:latest",
        "evidence_refs": ["evidence:1"],
    }


def test_agi_orchestrator_preserves_unknown_specialists():
    result = build_agi_orchestration_packet(**_base_kwargs())
    assert result["human_level_agi_claimed"] is False
    assert result["asi_claimed"] is False
    assert result["unknown_is_zero"] is False
    assert result["execution_ready"] is False
    assert result["recommended_cognitive_workstream"]["workstream"] == (
        "close_evidence_gaps"
    )


def test_agi_orchestrator_prefers_blocker_resolution():
    result = build_agi_orchestration_packet(
        **_base_kwargs(),
        predictive_revenue={
            "status": "AVAILABLE",
            "predicted_revenue_cents": 100000,
            "actual_revenue": False,
        },
        predictive_cloud={
            "status": "AVAILABLE",
            "cloud_operating_score": 80,
            "constraints": {"state": "BLOCKED"},
            "actual_revenue": False,
        },
        future_trend={
            "status": "AVAILABLE",
            "future_opportunity_status": "AVAILABLE",
            "direction": "up",
            "trend_confidence": 0.8,
            "trend_opportunity_alignment": 0.7,
            "causal_claim": False,
        },
        quantum_optimization={
            "status": "AVAILABLE",
            "qaoa_ready": False,
            "external_solver_called": False,
        },
        economic_memory={
            "status": "OBSERVED",
            "verified_outcomes_only_for_outcome_conditioned_memory": True,
            "outcome_conditioned_memory_count": 4,
            "model_weight_mutation_authorized": False,
        },
    )
    assert result["recommended_cognitive_workstream"]["workstream"] == (
        "resolve_governance_or_capacity_constraints"
    )
    assert result["external_action_performed"] is False


def test_agi_orchestrator_routes_quantum_benchmark_when_ready():
    result = build_agi_orchestration_packet(
        **_base_kwargs(),
        predictive_revenue={
            "status": "AVAILABLE",
            "predicted_revenue_cents": 100000,
            "actual_revenue": False,
        },
        predictive_cloud={
            "status": "AVAILABLE",
            "cloud_operating_score": 85,
            "constraints": {"state": "CLEAR"},
            "actual_revenue": False,
        },
        future_trend={
            "status": "AVAILABLE",
            "future_opportunity_status": "AVAILABLE",
            "direction": "up",
            "trend_confidence": 0.8,
            "trend_opportunity_alignment": 0.7,
            "causal_claim": False,
        },
        quantum_optimization={
            "status": "AVAILABLE",
            "qaoa_ready": True,
            "model_type": "QUBO",
            "external_solver_called": False,
            "quantum_advantage_claimed": False,
        },
        economic_memory={
            "status": "OBSERVED",
            "verified_outcomes_only_for_outcome_conditioned_memory": True,
            "outcome_conditioned_memory_count": 4,
            "model_weight_mutation_authorized": False,
        },
    )
    workstreams = [
        row["workstream"]
        for row in result["candidate_workstreams"]
    ]
    assert "benchmark_quantum_candidate" in workstreams
    assert result["verification_requirements"][
        "classical_reference_required_for_quantum_claim"
    ] is True
    assert result["execution_authority"] == "none"


def test_agi_orchestrator_builds_memory_query():
    result = build_agi_orchestration_packet(
        **_base_kwargs(),
        entity_refs=["buyer:1"],
        topic_keys=["predictive_revenue", "quantum"],
    )
    query = result["memory_query"]
    assert query["task_type"] == "planning"
    assert query["entity_refs"] == ["buyer:1"]
    assert query["retrieval_only"] is True


def test_agi_orchestrator_previews_read_only_research_dispatch():
    result = build_agi_orchestration_packet(
        **_base_kwargs(),
        execution_job={
            "job_id": "athena-research-1",
            "capability": "public_research",
            "department": "Intelligence",
            "authority": "observe",
            "source_ref": "plan:athena:1",
            "evidence_domains": ["public_web"],
            "success_condition": "Return source-attributed findings.",
        },
    )

    preview = result["execution_route_preview"]
    assert preview["route"]["worker_key"] == "agent_reach"
    assert preview["route"]["eligible"] is True
    assert preview["execution_performed"] is False
    assert preview["lease_acquired"] is False
    assert preview["authority_expanded"] is False
    assert preview["execution_authority"] == "none"
    assert result["execution_ready"] is False


def test_agi_orchestrator_requires_bounded_repo_write_contract():
    import pytest

    from empire_os.agi_orchestrator import build_execution_route_preview

    job = {
        "job_id": "athena-code-1",
        "capability": "backend_code",
        "department": "Engineering",
        "authority": "internal_write",
        "source_ref": "plan:athena:code:1",
        "success_condition": "Focused regression tests pass.",
        "required_tests": ["tests/test_agi_orchestrator.py"],
    }

    with pytest.raises(ValueError, match="allowed_paths"):
        build_execution_route_preview(job)


def test_agi_orchestrator_routes_repo_work_with_lease_and_fallback():
    from empire_os.agi_orchestrator import build_execution_route_preview

    preview = build_execution_route_preview(
        {
            "job_id": "athena-code-2",
            "capability": "backend_code",
            "department": "Engineering",
            "authority": "internal_write",
            "source_ref": "plan:athena:code:2",
            "allowed_paths": ["empire_os/agi_orchestrator.py"],
            "success_condition": "Focused regression tests pass.",
            "required_tests": ["tests/test_agi_orchestrator.py"],
        },
        unavailable_workers=["hermes"],
    )

    assert preview["route"]["worker_key"] == "pi"
    assert preview["route"]["requires_mutation_lease"] is True
    assert preview["execution_performed"] is False
    assert preview["lease_acquired"] is False
    assert preview["execution_authority"] == "none"


def test_agi_orchestrator_rejects_external_execution_authority():
    import pytest

    from empire_os.agi_orchestrator import build_execution_route_preview

    with pytest.raises(ValueError, match="observe/internal_write"):
        build_execution_route_preview(
            {
                "job_id": "athena-external-1",
                "capability": "outreach.send",
                "department": "Outbound",
                "authority": "governed_external",
                "source_ref": "plan:athena:external:1",
                "success_condition": "No external action in preview.",
            }
        )


def test_agi_orchestrator_rejects_string_as_path_list():
    import pytest

    from empire_os.agi_orchestrator import build_execution_route_preview

    with pytest.raises(ValueError, match="allowed_paths must be a sequence"):
        build_execution_route_preview(
            {
                "job_id": "athena-code-3",
                "capability": "backend_code",
                "department": "Engineering",
                "authority": "internal_write",
                "source_ref": "plan:athena:code:3",
                "allowed_paths": "empire_os/agi_orchestrator.py",
                "success_condition": "Focused regression tests pass.",
                "required_tests": ["tests/test_agi_orchestrator.py"],
            }
        )
