"""Validation for the shared Empire AI platform and product composition contract.

This validates architecture declarations only. It does not activate products,
grant agent permissions, connect databases, dispatch tools or prove runtime
capabilities are implemented.
"""
from __future__ import annotations

from typing import Any, Mapping

from .contracts import ContractError

EXPECTED_FRONTIER_SYSTEMS = (
    "constitutional-kernel",
    "epistemic-integrity-system",
    "temporal-intelligence-fabric",
    "universal-causal-intelligence-engine",
    "organism-metabolism-resource-economy",
    "immune-cyber-defence-organism",
    "collective-intelligence-disagreement-system",
    "universal-capability-genome",
    "autonomous-opportunity-discovery-system",
    "human-organism-collaboration-fabric",
    "anti-fragility-adaptive-resilience-system",
    "universal-evolution-future-compatibility-system",
)
EXPECTED_REALITY_STATES = ("observed", "predicted", "simulated", "target")
EXPECTED_NODE_LIFECYCLE = (
    "conception", "design", "genesis", "validation", "registration",
    "integration", "operation", "adaptation", "replication", "retirement",
)
EXPECTED_PRODUCT_IDS = {
    "smb-autonomous-business",
    "enterprise-intelligence-platform",
}
REQUIRED_SMB_CAPABILITIES = {
    "business_digital_twin",
    "market_customer_and_competitor_intelligence",
    "lead_generation_qualification_and_sales",
    "marketing_and_growth_optimisation",
    "financial_forecasting_cashflow_and_unit_economics",
    "operations_workforce_and_supply_chain_intelligence",
    "governed_autonomous_workflows",
    "human_approval_and_escalation",
    "verified_outcome_learning",
}
REQUIRED_ENTERPRISE_CONTROLS = {
    "federated_identity", "rbac", "abac", "tenant_isolation",
    "entity_scope_enforcement", "policy_gateway", "immutable_audit",
    "data_residency", "private_or_hybrid_deployment",
    "backup_and_disaster_recovery",
}


def _unique_ids(items: list[Mapping[str, Any]], label: str) -> set[str]:
    if any(not isinstance(item, Mapping) for item in items):
        raise ContractError(f"{label} entries must be objects")
    ids = [item.get("id") for item in items]
    if any(not isinstance(value, str) or not value.strip() for value in ids):
        raise ContractError(f"{label} entries require non-empty ids")
    if len(ids) != len(set(ids)):
        raise ContractError(f"{label} ids must be unique")
    return set(ids)


def validate_platform_architecture(
    architecture: Mapping[str, Any],
    *,
    known_harness_ids: set[str] | None = None,
    known_workflow_ids: set[str] | None = None,
) -> dict[str, Any]:
    """Validate complete approved platform scope and reusable product composition."""
    if not isinstance(architecture, Mapping):
        raise ContractError("platform architecture must be an object")
    required = (
        "schema_version", "architecture_id", "owner", "founder_approval",
        "implementation_status", "canonical_stack", "cognitive_architecture_source",
        "shared_platform", "product_profiles", "vertical_portfolios", "activation_gates",
    )
    missing = [field for field in required if field not in architecture]
    if missing:
        raise ContractError(f"platform architecture missing: {', '.join(missing)}")
    if architecture["schema_version"] != 1:
        raise ContractError("unsupported platform architecture schema_version")
    if architecture["owner"] != "ATHENA":
        raise ContractError("platform architecture owner must remain ATHENA")
    approval = architecture["founder_approval"]
    if not isinstance(approval, Mapping) or approval.get("status") != "approved":
        raise ContractError("founder-approved architecture direction must be recorded")
    if architecture["implementation_status"] != "proposed":
        raise ContractError("architecture contract must not claim platform implementation is live")

    stack = architecture["canonical_stack"]
    if not isinstance(stack, Mapping) or (
        stack.get("kernel") != "EmpireOS"
        or stack.get("platform_substrate") != "Predictive Cloud Fabric"
        or stack.get("economic_decision_layer") != "Predictive Revenue Fabric"
        or stack.get("canonical_architecture_ref") != "docs/architecture/PREDICTIVE_CLOUD_FABRIC_V1.md"
    ):
        raise ContractError("platform composition must preserve the approved EmpireOS / Predictive Cloud / Predictive Revenue stack")

    architecture_source = stack.get("canonical_architecture_source")
    if not isinstance(architecture_source, Mapping) or (
        architecture_source.get("branch") != "agent/solar-commercial-owner-release-review-20261027"
        or architecture_source.get("commit_sha") != "aef456f77eaa350177164d74e8be8b3e75d9a99b"
        or architecture_source.get("integration_status") != "not_present_on_harness_pr_branch"
    ):
        raise ContractError("canonical Predictive Cloud architecture source and branch status must be explicit")

    cognitive_source = architecture["cognitive_architecture_source"]
    if not isinstance(cognitive_source, Mapping) or (
        cognitive_source.get("branch") != "founder/athena-frontier-foundation-v1-20261227"
        or cognitive_source.get("commit_sha") != "df76a9cad78241c07b087f26368502aeb818466b"
        or cognitive_source.get("strategic_layers") != 10
        or cognitive_source.get("cognitive_stages") != 19
        or cognitive_source.get("integration_status") != "not_present_on_harness_pr_branch"
    ):
        raise ContractError("ATHENA cognitive architecture source and preserved layer counts must be explicit")

    shared = architecture["shared_platform"]
    if not isinstance(shared, Mapping) or shared.get("status") != "proposed":
        raise ContractError("shared platform must remain proposed until runtime verification")
    if shared.get("id") != "predictive-cloud-fabric":
        raise ContractError("shared platform must extend the canonical Predictive Cloud Fabric, not create a parallel platform")
    existing_assets = shared.get("existing_assets")
    if not isinstance(existing_assets, list) or not existing_assets:
        raise ContractError("existing_assets inventory is required to enforce reuse-before-build")
    _unique_ids(existing_assets, "existing_assets")
    if any(
        item.get("source_branch") != "founder/athena-frontier-foundation-v1-20261227"
        or item.get("source_commit") != "df76a9cad78241c07b087f26368502aeb818466b"
        or item.get("availability_on_harness_pr_branch") != "not_present"
        for item in existing_assets
    ):
        raise ContractError("cross-branch existing asset provenance must remain explicit")
    if not isinstance(shared.get("inventory_scope"), Mapping) or (
        shared["inventory_scope"].get("branch") != "founder/athena-frontier-foundation-v1-20261227"
        or shared["inventory_scope"].get("commit_sha") != "df76a9cad78241c07b087f26368502aeb818466b"
    ):
        raise ContractError("existing asset inventory branch and commit must be explicit")
    if not shared.get("architecture_gaps"):
        raise ContractError("architecture_gaps must identify incomplete capabilities without claiming completion")
    foundations = shared.get("foundation_substrates")
    if not isinstance(foundations, list) or not foundations:
        raise ContractError("shared platform foundation_substrates must be non-empty")
    foundation_ids = _unique_ids(foundations, "foundation_substrates")
    required_foundations = {
        "business-world-model", "digital-twin", "knowledge-graph",
        "persistent-memory", "evidence-provenance", "predictive-intelligence",
        "simulation-and-counterfactuals", "autoresearch",
        "governed-agent-execution", "evaluation-and-learning",
    }
    if not required_foundations <= foundation_ids:
        raise ContractError("shared platform is missing required intelligence foundations")

    frontier = shared.get("frontier_systems")
    if not isinstance(frontier, list):
        raise ContractError("frontier_systems must be a list")
    frontier_ids = [item.get("id") for item in frontier if isinstance(item, Mapping)]
    if len(frontier_ids) != len(frontier) or tuple(frontier_ids) != EXPECTED_FRONTIER_SYSTEMS:
        raise ContractError("all 12 approved frontier systems must be present in canonical order")
    if any(item.get("status") != "proposed" for item in frontier):
        raise ContractError("frontier systems must not claim implementation status without verification")

    if tuple(shared.get("reality_states", ())) != EXPECTED_REALITY_STATES:
        raise ContractError("reality_states must preserve observed, predicted, simulated and target")
    if tuple(shared.get("node_lifecycle", ())) != EXPECTED_NODE_LIFECYCLE:
        raise ContractError("node_lifecycle does not match the approved universal lifecycle")

    products = architecture["product_profiles"]
    if not isinstance(products, list):
        raise ContractError("product_profiles must be a list")
    product_ids = _unique_ids(products, "product_profiles")
    if product_ids != EXPECTED_PRODUCT_IDS:
        raise ContractError("both SMB and Enterprise product profiles are required")
    for product in products:
        if product.get("status") != "proposed":
            raise ContractError(f"product profile {product['id']} must remain proposed")
        if product.get("operator_product") != "GHOST":
            raise ContractError(f"product profile {product['id']} must use the approved GHOST operator")
        binding = product.get("agent_binding")
        if not isinstance(binding, Mapping) or (
            binding.get("product_identity") != "GHOST"
            or binding.get("status") != "existing_product_source_and_runtime_not_verified"
        ):
            raise ContractError(f"product profile {product['id']} must preserve GHOST identity without claiming runtime integration")
        legacy = product.get("legacy_agent_reference")
        if product["id"] == "smb-autonomous-business" and (
            not isinstance(legacy, Mapping)
            or legacy.get("agent_id") != "business-agent"
            or legacy.get("status") != "legacy_limited_not_active_operator"
        ):
            raise ContractError("legacy business-agent must not be represented as the active SMB operator")
        if product.get("shared_platform_id") != shared.get("id"):
            raise ContractError(f"product profile {product['id']} must inherit the shared platform")
        if set(product.get("frontier_capability_refs", ())) != set(EXPECTED_FRONTIER_SYSTEMS):
            raise ContractError(f"product profile {product['id']} must inherit all 12 frontier systems")
        if not product.get("foundation_refs"):
            raise ContractError(f"product profile {product['id']} requires shared foundation references")

    smb = next(item for item in products if item["id"] == "smb-autonomous-business")
    if not REQUIRED_SMB_CAPABILITIES <= set(smb.get("required_product_capabilities", ())):
        raise ContractError("SMB profile is missing core autonomous business capabilities")

    enterprise = next(item for item in products if item["id"] == "enterprise-intelligence-platform")
    if not REQUIRED_ENTERPRISE_CONTROLS <= set(enterprise.get("controls", ())):
        raise ContractError("Enterprise profile is missing required federation and governance controls")

    portfolios = architecture["vertical_portfolios"]
    if not isinstance(portfolios, list) or not portfolios:
        raise ContractError("vertical_portfolios must be a non-empty list")
    portfolio_ids = _unique_ids(portfolios, "vertical_portfolios")
    if "solar-industry-intelligence" not in portfolio_ids:
        raise ContractError("Solar industry portfolio must be present")
    for portfolio in portfolios:
        if portfolio.get("status") != "proposed":
            raise ContractError(f"vertical portfolio {portfolio['id']} must remain proposed")
        if portfolio.get("shared_platform_id") != shared.get("id"):
            raise ContractError(f"vertical portfolio {portfolio['id']} must use the shared platform")
        if set(portfolio.get("product_profile_refs", ())) != EXPECTED_PRODUCT_IDS:
            raise ContractError(f"vertical portfolio {portfolio['id']} must compose into SMB and Enterprise")
        if set(portfolio.get("frontier_capability_refs", ())) != set(EXPECTED_FRONTIER_SYSTEMS):
            raise ContractError(f"vertical portfolio {portfolio['id']} must inherit all frontier systems")
        if not portfolio.get("harness_refs") or not portfolio.get("workflow_refs"):
            raise ContractError(f"vertical portfolio {portfolio['id']} requires reusable harnesses and workflows")
        if portfolio.get("runtime_status") != "not_integrated":
            raise ContractError(f"vertical portfolio {portfolio['id']} cannot claim runtime integration")
        if known_harness_ids is not None:
            unknown = set(portfolio["harness_refs"]) - known_harness_ids
            if unknown:
                raise ContractError(f"unknown harness references: {', '.join(sorted(unknown))}")
        if known_workflow_ids is not None:
            unknown = set(portfolio["workflow_refs"]) - known_workflow_ids
            if unknown:
                raise ContractError(f"unknown workflow references: {', '.join(sorted(unknown))}")

    gates = architecture["activation_gates"]
    if not isinstance(gates, list) or len(gates) < 8 or any(
        not isinstance(gate, str) or not gate.strip() for gate in gates
    ):
        raise ContractError("activation_gates must contain explicit non-empty controls")

    return dict(architecture)
