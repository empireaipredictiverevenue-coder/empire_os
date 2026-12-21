"""Existing worker roles are inventory, NOT trusted online agent identities."""
from empire_os.agent_collaboration_readiness import review_existing_agent_collaboration


def test_no_credential_or_connected_worker_is_invented(tmp_path):
    result = review_existing_agent_collaboration(tmp_path)
    assert result["existing_department_definitions"] > 0
    assert result["existing_role_definitions"] > 0
    assert result["existing_execution_worker_catalogue"] > 0
    assert result["status"] == "CODE_INTEGRATED_CREDENTIAL_AND_RUNTIME_BINDING_HELD"
    assert result["trusted_agent_credentials_verified"] is False
    assert result["per_agent_process_identity_proven"] is False
    assert result["runtime_message_delivery_activated"] is False
    assert result["model_tool_execution_activated_by_collaboration"] is False
    assert result["external_outbound_authority"] == "none"
    assert result["payment_authority"] == "none"
    assert result["unbound_canonical_queue_counts"]["ready"] == 0
    assert not (tmp_path / "runtime").exists()


def test_no_secret_values_or_private_task_bodies_emitted(tmp_path):
    from empire_os.department_work_queue import DepartmentWorkQueue
    queue = DepartmentWorkQueue(tmp_path)
    queue.enqueue_step(
        plan_id="synthetic",
        step={
            "step_id": "task-one",
            "goal_key": "safe",
            "department_keys": ["sales_revenue"],
            "target_component": "identity_enrichment",
            "action": "inspect",
            "authority": "observe",
            "intelligence_request": {"untrusted": "NEVER_IN_READINESS"},
        },
    )
    result = review_existing_agent_collaboration(tmp_path)
    assert result["unbound_canonical_queue_counts"]["ready"] == 1
    assert "NEVER_IN_READINESS" not in str(result)



def test_btmi_role_contracts_are_visible_in_readiness_without_activation(tmp_path):
    result = review_existing_agent_collaboration(tmp_path)
    assert result["btmi_role_component_contract_status"] == "DECLARED_NOT_ACTIVATED"
    contracts = result["btmi_role_component_contracts"]
    assert result["btmi_role_component_contract_count"] == 7
    assert set(contracts) == {
        "business_diagnostics",
        "transformation_programme",
        "managed_services",
        "ai_workforce_supervision",
        "customer_outcomes",
        "service_quality",
        "service_economics",
    }
    assert all(row["initial_operating_mode"] == "OBSERVE" for row in contracts.values())
    assert all(row["execution_authority"] == "none" for row in contracts.values())
    assert result["trusted_agent_credentials_verified"] is False
    assert result["runtime_message_delivery_activated"] is False
    assert not (tmp_path / "runtime").exists()


def test_btmi_runtime_gaps_are_reported_without_runtime_activation(tmp_path):
    result = review_existing_agent_collaboration(tmp_path)
    gaps = result["btmi_role_runtime_gap_assessment"]
    summary = result["btmi_role_runtime_gap_summary"]
    assert len(gaps) == 7
    assert all(
        row["status"] == "DECLARED_RUNTIME_NOT_BOUND"
        for role, row in gaps.items() if role != "business_diagnostics"
    )
    assert all(row["dedicated_managed_process_binding"] is False for row in gaps.values())
    assert gaps["business_diagnostics"]["dedicated_role_adapter_registered"] is True
    assert all(
        row["dedicated_role_adapter_registered"] is False
        for role, row in gaps.items() if role != "business_diagnostics"
    )
    assert gaps["business_diagnostics"]["status"] == "ADAPTER_REGISTERED_RUNTIME_NOT_BOUND"
    assert all(row["credential_provisioned"] is False for row in gaps.values())
    assert all(row["runtime_process_inspected"] is False for row in gaps.values())
    assert summary["dedicated_role_process_bindings"] == 0
    assert summary["dedicated_role_adapters"] == 1
    assert summary["registered_btmi_role_adapter_count"] == 1
    assert summary["dedicated_role_credentials"] == 0
    assert summary["generic_safe_command_count"] == 4
    assert summary["generic_safe_commands_are_btmi_role_adapters"] is False
    assert summary["activation_performed"] is False
    assert not (tmp_path / "runtime").exists()
