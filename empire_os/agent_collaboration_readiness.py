"""Read-only truth check for existing Department agent communication readiness.

"Role declared" is NOT "agent instance online". No runtime credential,
network, process, model or database access. No activation side effects.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from empire_os.agent_execution_plane import worker_registry_snapshot
from empire_os.departments import (
    default_departments,
    department_role_component_contracts,
)
from empire_os.department_collaboration import build_kanban_board


def review_existing_agent_collaboration(
    root: str | Path, *, include_managed_runtime_identity: bool = False,
) -> dict[str, Any]:
    root = Path(root).resolve()
    departments = default_departments()
    workers = worker_registry_snapshot()
    board = build_kanban_board(root, max_cards_per_lane=1)
    counts = {name: lane["total"] for name, lane in board["lanes"].items()}
    btmi_contracts = department_role_component_contracts()
    from empire_os.agent_runtime_identity_evidence import MANAGED_WORKERS
    from empire_os.department_worker import BTMI_ROLE_ADAPTERS, SAFE_COMMANDS

    btmi_role_names = sorted(btmi_contracts["contracts"])
    btmi_runtime_gaps = {
        role: {
            "role_contract_declared": True,
            "dedicated_managed_process_binding": any(
                worker.department == "business_transformation_managed_intelligence"
                and worker.role == role
                for worker in MANAGED_WORKERS
            ),
            "dedicated_worker_identity_registered": any(
                worker.department == "business_transformation_managed_intelligence"
                and worker.role == role
                for worker in MANAGED_WORKERS
            ),
            "dedicated_role_adapter_registered": role in BTMI_ROLE_ADAPTERS,
            "credential_provisioned": False,
            "runtime_process_inspected": False,
            "message_delivery_verified": False,
            "execution_authority": "none",
            "status": (
                "ADAPTER_REGISTERED_RUNTIME_NOT_BOUND"
                if role in BTMI_ROLE_ADAPTERS
                else "DECLARED_RUNTIME_NOT_BOUND"
            ),
        }
        for role in btmi_role_names
    }

    result = {
        "schema_version": "empire.agent_collaboration_readiness.v1",
        "status": "CODE_INTEGRATED_CREDENTIAL_AND_RUNTIME_BINDING_HELD",
        "operating_mode": "OBSERVE",
        "existing_department_definitions": len(departments),
        "existing_role_definitions": sum(len(d.agent_roles) for d in departments),
        "btmi_role_component_contract_status": btmi_contracts["status"],
        "btmi_role_component_contract_count": len(btmi_contracts["contracts"]),
        "btmi_role_component_contracts": btmi_contracts["contracts"],
        "btmi_role_runtime_gap_assessment": btmi_runtime_gaps,
        "btmi_role_runtime_gap_summary": {
            "role_count": len(btmi_role_names),
            "dedicated_role_process_bindings": 0,
            "dedicated_role_adapters": len(BTMI_ROLE_ADAPTERS),
            "dedicated_role_credentials": 0,
            "runtime_process_inspection_performed": False,
            "generic_safe_command_count": len(SAFE_COMMANDS),
            "generic_safe_commands_are_btmi_role_adapters": False,
            "registered_btmi_role_adapter_count": len(BTMI_ROLE_ADAPTERS),
            "activation_performed": False,
        },
        "existing_execution_worker_catalogue": len(workers.get("workers", ())),
        "roles_are_not_connected_agent_instances": True,
        "trusted_agent_credentials_verified": False,
        "per_agent_process_identity_proven": False,
        "runtime_message_delivery_activated": False,
        "model_tool_execution_activated_by_collaboration": False,
        "browser_kanban_authenticated": False,
        "crm_tenant_read_endpoint_source_present": (
            (root / "empire_os/revenue_crm_api.py").is_file()
        ),
        "global_internal_board_exposed_to_tenant": False,
        "unbound_canonical_queue_counts": counts,
        "untrusted_agent_messages_cannot_approve_work": True,
        "external_outbound_authority": "none",
        "payment_authority": "none",
        "execution_authority": "none",
        "next_gate": "identity_provenance_and_runtime_credential_provisioning",
    }
    if include_managed_runtime_identity:
        from empire_os.agent_runtime_identity_evidence import inspect_agent_team
        result["managed_runtime_identity_evidence"] = inspect_agent_team()
    return result
