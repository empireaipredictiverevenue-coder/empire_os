"""BTMI customer evidence preview: tenant-authenticated, read-only and fail-closed."""
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from empire_os.revenue_crm_api import (
    AuthenticatedRevenueCrmRead,
    create_revenue_crm_router,
)
from empire_os.revenue_crm_transport import (
    PostgresRevenueCrmRepository,
    RevenueCrmTransportError,
)
from empire_os.btmi_business_diagnostics import (
    build_btmi_customer_diagnostic_preview,
)

TENANT_A = "00000000-0000-0000-0000-000000000101"
TENANT_B = "00000000-0000-0000-0000-000000000102"
PROSPECT = "00000000-0000-0000-0000-000000000003"


def row(*, tenant=TENANT_A, prospect=PROSPECT):
    return {
        "tenant_id": tenant,
        "prospect_id": prospect,
        "business_name": "Example Roofing Ltd",
        "niche": "roofing",
        "metro": "Manchester",
        "prospect_status": "qualified",
    }


class TenantRepository(PostgresRevenueCrmRepository):
    def __init__(self, tenant_id, result, binding=None):
        self.tenant_id = tenant_id
        self.result = result
        self.binding = binding
        self.calls = []
        self.binding_calls = []

    def prospect(self, prospect_id):
        self.calls.append(prospect_id)
        return self.result

    def prospect_binding_evidence(self, prospect_id):
        self.binding_calls.append(prospect_id)
        return self.binding


def client_for(repository, *, trusted_tenant):
    app = FastAPI()
    app.state.trusted_tenant = trusted_tenant

    def resolve(request):
        tenant = request.app.state.trusted_tenant
        if tenant is None:
            return None
        return AuthenticatedRevenueCrmRead(
            tenant_id=tenant,
            repository=repository,
        )

    app.include_router(create_revenue_crm_router(
        resolve_authenticated_read=resolve,
    ))
    return TestClient(app)


def test_customer_preview_uses_one_tenant_scoped_record_and_holds_diagnosis():
    repository = TenantRepository(TENANT_A, row())
    result = build_btmi_customer_diagnostic_preview(
        repository,
        authenticated_tenant_id=TENANT_A,
        prospect_id=PROSPECT,
    )

    assert repository.calls == [PROSPECT]
    assert result["status"] == "HOLD_CUSTOMER_RELATIONSHIP_AND_DIAGNOSTIC_EVIDENCE"
    assert result["diagnostic_available"] is False
    assert result["assessment"] is None
    assert result["customer_record"]["business_name"] == "Example Roofing Ltd"
    assert result["source_record"]["tenant_relationship"] == (
        "authorised_by_existing_tenant_scoped_crm_view"
    )
    assert result["source_record"]["binding_kind"] is None
    assert result["source_record"]["binding_evidence_ref"] is None
    assert result["source_record"]["binding_lookup"] == "not_found_or_ambiguous"
    assert result["evidence_assessment"]["canonical_customer_binding_present"] is False
    assert repository.binding_calls == [PROSPECT]
    assert result["evidence_assessment"]["source_record_count"] == 1
    assert result["evidence_assessment"]["independent_sources_verified"] is False
    assert result["evidence_assessment"]["customer_relationship_verified"] is False
    assert result["evidence_assessment"]["financial_performance_verified"] is False
    assert result["tenant_data_accessed"] is True
    assert result["customer_data_mutated"] is False
    assert result["external_execution_performed"] is False
    assert result["model_invoked"] is False
    source_gaps = result["diagnostic_source_availability"]
    assert source_gaps["inspection_mode"] == "SOURCE_CODE_INVENTORY_ONLY"
    assert source_gaps["live_database_inspected"] is False
    assert source_gaps["customer_records_read"] is False
    assert source_gaps["satisfies_diagnostic_evidence_gate"] is False
    identity_join = source_gaps["customer_identity_join"]
    assert identity_join["status"] == (
        "NO_CANONICAL_BUYER_TO_BUSINESS_ENTITY_MAPPING"
    )
    candidate_links = identity_join["candidate_stage_relationships"]
    scout_candidate = next(
        item for item in candidate_links
        if item["source"].endswith(":buyer_scout_candidates")
    )
    assert scout_candidate["fields"] == [
        "canonical_buyer_id",
        "canonical_prospect_id",
    ]
    assert scout_candidate["status"] == (
        "CANDIDATE_RECONCILIATION_NOT_CANONICAL_ENTITY_BINDING"
    )
    review = next(
        item for item in candidate_links
        if item["source"].endswith(":buyer_candidate_reviews")
    )
    assert review["fields"] == ["prospect_id", "entity_id"]
    assert review["status"] == (
        "PROSPECT_REVIEW_ASSOCIATION_NOT_BUYER_BINDING"
    )
    contextual = identity_join["contextual_buyer_entity_relationships"]
    closer = next(item for item in contextual if item["source"].endswith(":closer_cases"))
    assert closer["fields"] == [
        "buyer_id", "entity_id", "prospect_id", "outbound_intent_id", "reply_id",
    ]
    assert closer["status"] == "CLOSER_CASE_CONTEXT_NOT_BUYER_OWNERSHIP"
    conversation = next(
        item for item in contextual
        if item["source"].endswith(":empire_conversations")
    )
    assert conversation["status"] == "CONVERSATION_CONTEXT_NOT_BUYER_OWNERSHIP"
    commercial = next(
        item for item in contextual
        if item["source"].endswith(":commercial_evidence_registry")
    )
    assert commercial["status"] == (
        "COMMERCIAL_EVIDENCE_LINEAGE_NOT_BUYER_ENTITY_BINDING"
    )
    assert identity_join["buyer_base_identity_fields"] == [
        "buyer_name", "email", "contact_name", "org_id",
    ]
    reconciliation = identity_join["buyer_identity_reconciliation"]
    assert reconciliation["status"] == "EMAIL_DOMAIN_HEURISTIC_NOT_LEGAL_IDENTITY"
    assert reconciliation["admissible_as_legal_entity_binding"] is False
    registry = identity_join["official_registry_identity"]
    assert registry["status"] == "EXACT_UK_REGISTRY_OBSERVATION_AVAILABLE_BUYER_AUTHORITY_UNPROVEN"
    assert any("do not prove signatory authority" in item for item in registry["limitations"])
    evidence_gate = identity_join["buyer_entity_evidence_verification"]
    assert evidence_gate["status"] == "ED25519_AND_CANONICAL_HMAC_PRINCIPAL_READER_AND_DERIVATION_DEFINED_NOT_PROVISIONED"
    assert any("no trusted reviewer public keys" in item for item in evidence_gate["limitations"])
    reviewer_authority = identity_join["reviewer_authority_source"]
    assert reviewer_authority["status"] == "ROLE_DECLARED_SOURCE_ONLY_MIGRATION_078_HELD_NOT_PROVISIONED"
    assert reviewer_authority["dedicated_reviewer_role"] == "legal_identity_reviewer"
    assert reviewer_authority["dedicated_reviewer_permission"] == "buyer_entity_contracting_binding"
    assert reviewer_authority["membership_authority_adapter"] == "BuyerEntityCanonicalReviewerMembership"
    assert reviewer_authority["membership_migration"] == "078_legal_identity_reviewer_membership_role_held.sql"
    assert reviewer_authority["membership_foundation_migration"] == "041_crm_membership_authority.sql"
    assert reviewer_authority["human_principal_independence"] == "CANONICAL_HMAC_MEMBERSHIP_READER_DEFINED_MIGRATION_079_HELD"
    assert reviewer_authority["human_principal_migration"] == "079_membership_human_principal_reader_held.sql"
    assert reviewer_authority["human_principal_reader"] == "EmpireDbHumanPrincipalReader"
    assert reviewer_authority["hmac_derivation"] == "derive_tenant_scoped_human_principal_hmac"
    assert reviewer_authority["hmac_key_delivery_pattern"] == "systemd_LoadCredential_pattern_existing_no_unit_or_key_provisioned"
    assert any("migration 079 reader grant" in item for item in reviewer_authority["limitations"])
    assert any("held and unapplied" in item for item in reviewer_authority["limitations"])
    assert reviewer_authority["existing_reviewer_permission"] == "gtm:independent-research-review"
    assert identity_join["first_party_identity_bridge"]["status"] == (
        "PROSPECT_TO_ENTITY_AND_PERSON_BRIDGE_NOT_BUYER_LINK"
    )
    tenant_binding = identity_join["tenant_entity_binding"]
    assert tenant_binding["status"] == "TENANT_TO_ENTITY_SCOPE_ONLY"
    assert "buyer_id" not in tenant_binding["fields"]
    crm_projection = identity_join["revenue_crm_buyer_projection"]
    assert crm_projection["status"] == "TENANT_SCOPED_BUYER_VIEW_WITHOUT_ENTITY_LINK"
    assert "entity_id" not in crm_projection["fields"]
    extension = identity_join["minimum_safe_extension"]
    assert extension["status"] == "SOURCE_CONTRACT_AND_HELD_SCHEMA_PREPARED"
    assert extension["relationship_kind_initial_scope"] == "contracting_entity"
    assert extension["implementation_authority"] == (
        "held_source_only_no_migration_application_or_database_write"
    )
    assert any("separate verified customer mandate" in item for item in extension["diagnostic_boundary"])
    assert identity_join["canonical_buyer_entity_link_found"] is False
    assert identity_join["tenant_entity_binding_to_buyer_link_found"] is False
    assert identity_join["lead_allocation_is_customer_identity_evidence"] is False
    assert identity_join["customer_identity_join_admitted"] is False
    assert any(
        "lead recipient with the lead business" in limitation
        for limitation in identity_join["limitations"]
    )
    finance = source_gaps["financial_performance"]
    assert finance["customer_evidence_admitted"] is False
    assert finance["status"] == "NO_ADMISSIBLE_CUSTOMER_FINANCE_READER"
    assert {
        item["component"] for item in finance["existing_candidates"]
    } == {
        "predictive_revenue_canonical_reader",
        "predictive_revenue_tenant_order_cohort",
        "predictive_direct_bsc_cash_candidate",
        "predictive_revenue_reversal_signals",
        "paid_search_fulfilment_reader",
        "economic_signal_reader",
        "revenue_pulse",
    }
    event_reader = next(
        item for item in finance["existing_candidates"]
        if item["component"] == "predictive_revenue_canonical_reader"
    )
    assert event_reader["status"] == (
        "PREPARED_ONLY_DEDICATED_ROLE_NOT_PROVISIONED"
    )
    order_cohort = next(
        item for item in finance["existing_candidates"]
        if item["component"] == "predictive_revenue_tenant_order_cohort"
    )
    assert order_cohort["status"] == (
        "PREPARED_ONLY_DEDICATED_LOGIN_NOT_PROVISIONED"
    )
    assert any(
        "does not return canonical business entity ID" in limitation
        for limitation in order_cohort["limitations"]
    )
    direct_cash = next(
        item for item in finance["existing_candidates"]
        if item["component"] == "predictive_direct_bsc_cash_candidate"
    )
    assert "not finance-confirmed collected cash" in direct_cash["limitations"][0]
    operations = source_gaps["operational_performance"]
    assert operations["customer_evidence_admitted"] is False
    assert operations["status"] == "NO_ADMISSIBLE_CUSTOMER_OPERATIONS_READER"
    reversal = next(
        item for item in operations["existing_candidates"]
        if item["component"] == "predictive_revenue_reversal_signals"
    )
    assert reversal["status"] == (
        "PREPARED_ONLY_PER_ORDER_OPERATIONAL_SIGNALS"
    )
    assert "not a customer-wide operational KPI series or outcome census" in (
        reversal["limitations"]
    )
    retention = next(
        item for item in operations["existing_candidates"]
        if item["component"] == "revenue_crm_customer_success"
    )
    assert retention["status"] == (
        "READINESS_ROUTER_ONLY_CALLER_SUPPLIED_EVIDENCE"
    )
    assert result["execution_authority"] == "none"


def test_customer_preview_exposes_crm_journey_as_context_not_customer_performance():
    source = row()
    source.update({
        "conversation_id": "conversation-17",
        "conversation_state": "engaged",
        "conversation_updated_at": "2026-12-20T10:00:00+00:00",
        "closer_case_id": "closer-21",
        "closer_state": "proposal_ready",
        "closer_updated_at": "2026-12-20T11:00:00+00:00",
        "fulfilment_order_id": "fulfilment-31",
        "fulfilment_state": "delivered",
        "fulfilment_updated_at": "2026-12-20T12:00:00+00:00",
        "buyer_id": "buyer-41",
        "buyer_activation_state": "activated",
        "buyer_available_capacity": 4,
        "buyer_capacity_verified_at": "2026-12-20T09:00:00+00:00",
    })
    repository = TenantRepository(TENANT_A, source)
    result = build_btmi_customer_diagnostic_preview(
        repository,
        authenticated_tenant_id=TENANT_A,
        prospect_id=PROSPECT,
    )

    context = result["observed_commercial_context"]
    assert context["classification"] == (
        "empire_crm_pipeline_context_not_customer_performance"
    )
    economics = context["empire_offer_pipeline_economics"]
    assert economics["classification"] == (
        "empire_proposed_or_expected_deal_value_not_customer_financial_performance"
    )
    assert economics["price_cents"] is None
    assert economics["deal_probability"] is None
    assert economics["recognised_customer_revenue"] is None
    assert economics["realised_customer_gross_profit"] is None
    assert economics["source_is_customer_financial_performance"] is False
    assert context["conversation"]["source_projection"] == (
        "canonical_revenue_crm_prospects"
    )
    assert context["conversation"]["record_key"] == "conversation-17"
    assert context["conversation"]["underlying_source_record_read"] is False
    assert context["conversation"]["record_identity_independently_verified"] is False
    assert "record_ref" not in context["conversation"]
    assert context["conversation"]["state"] == "engaged"
    assert context["closer_case"]["state"] == "proposal_ready"
    assert context["fulfilment_order"]["state"] == "delivered"
    assert context["buyer_capacity"]["available_capacity"] == 4
    assert context["buyer_capacity"]["classification"] == (
        "lead_buyer_counterparty_supply_signal_not_customer_outcome"
    )
    assert context["source_is_customer_operational_performance"] is False
    assert context["independent_sources_verified"] is False
    assert context["satisfies_diagnostic_evidence_gate"] is False
    assert result["evidence_assessment"]["operational_performance_verified"] is False
    assert result["diagnostic_available"] is False
    assert result["execution_authority"] == "none"


def test_customer_preview_classifies_empire_deal_fields_as_non_customer_financials():
    source = row()
    source.update({"price_cents": 125000, "deal_probability": 0.72})
    result = build_btmi_customer_diagnostic_preview(
        TenantRepository(TENANT_A, source),
        authenticated_tenant_id=TENANT_A,
        prospect_id=PROSPECT,
    )
    economics = result["observed_commercial_context"]["empire_offer_pipeline_economics"]
    assert economics["price_cents"] == 125000
    assert economics["deal_probability"] == 0.72
    assert economics["recognised_customer_revenue"] is None
    assert economics["realised_customer_gross_profit"] is None
    assert economics["source_is_customer_financial_performance"] is False
    assert result["evidence_assessment"]["financial_performance_verified"] is False
    assert result["diagnostic_available"] is False


def test_customer_preview_rejects_cross_tenant_row():
    repository = TenantRepository(TENANT_A, row(tenant=TENANT_B))
    with pytest.raises(RevenueCrmTransportError):
        build_btmi_customer_diagnostic_preview(
            repository,
            authenticated_tenant_id=TENANT_A,
            prospect_id=PROSPECT,
        )


def test_customer_preview_rejects_repository_for_another_tenant():
    repository = TenantRepository(TENANT_B, row(tenant=TENANT_B))
    with pytest.raises(RevenueCrmTransportError):
        build_btmi_customer_diagnostic_preview(
            repository,
            authenticated_tenant_id=TENANT_A,
            prospect_id=PROSPECT,
        )
    assert repository.calls == []


def test_customer_preview_rejects_incomplete_business_identity():
    incomplete = row()
    incomplete["business_name"] = ""
    repository = TenantRepository(TENANT_A, incomplete)
    with pytest.raises(RevenueCrmTransportError):
        build_btmi_customer_diagnostic_preview(
            repository,
            authenticated_tenant_id=TENANT_A,
            prospect_id=PROSPECT,
        )



def test_customer_preview_records_unique_customer_binding_without_claiming_independent_verification():
    binding = {
        "tenant_id": TENANT_A,
        "prospect_id": PROSPECT,
        "entity_id": "00000000-0000-0000-0000-000000000777",
        "binding_kind": "customer",
        "binding_evidence_ref": "signed-customer-contract:ref-77",
    }
    repository = TenantRepository(TENANT_A, row(), binding=binding)
    result = build_btmi_customer_diagnostic_preview(
        repository,
        authenticated_tenant_id=TENANT_A,
        prospect_id=PROSPECT,
    )
    assert result["source_record"]["binding_kind"] == "customer"
    assert result["source_record"]["binding_evidence_ref"] == "signed-customer-contract:ref-77"
    assert result["source_record"]["binding_lookup"] == "unique_active_tenant_scoped_binding"
    assert result["source_record"]["binding_evidence_independently_verified"] is False
    assert result["evidence_assessment"]["canonical_customer_binding_present"] is True
    assert result["evidence_assessment"]["customer_relationship_verified"] is False
    assert result["diagnostic_available"] is False
    assert result["diagnostic_readiness"] == {
        "status": "HOLD_INDEPENDENT_EVIDENCE_INCOMPLETE",
        "requirement_count": 6,
        "requirements_met_count": 0,
        "independently_verified_requirement_count": 0,
        "blocking_domains": [
            "customer_relationship",
            "business_identity",
            "financial_performance",
            "operational_performance",
            "customer_objectives",
            "lawful_processing_scope",
        ],
        "diagnosis_available": False,
    }
    requirements = result["diagnostic_evidence_requirements"]
    assert [item["domain"] for item in requirements] == [
        "customer_relationship",
        "business_identity",
        "financial_performance",
        "operational_performance",
        "customer_objectives",
        "lawful_processing_scope",
    ]
    assert all(item["requirement_met"] is False for item in requirements)
    assert all(item["independently_verified"] is False for item in requirements)
    assert requirements[0]["status"] == (
        "CUSTOMER_BINDING_REFERENCE_PRESENT_UNVERIFIED"
    )
    assert requirements[2]["status"] == "NOT_SUPPLIED_TO_DIAGNOSTIC_PREVIEW"
    assert result["execution_authority"] == "none"


def test_prospect_binding_does_not_qualify_as_customer_relationship():
    binding = {
        "tenant_id": TENANT_A,
        "prospect_id": PROSPECT,
        "entity_id": "00000000-0000-0000-0000-000000000777",
        "binding_kind": "prospect",
        "binding_evidence_ref": "lead-source:record-77",
    }
    repository = TenantRepository(TENANT_A, row(), binding=binding)
    result = build_btmi_customer_diagnostic_preview(
        repository,
        authenticated_tenant_id=TENANT_A,
        prospect_id=PROSPECT,
    )
    assert result["source_record"]["binding_kind"] == "prospect"
    assert result["evidence_assessment"]["canonical_customer_binding_present"] is False
    assert result["evidence_assessment"]["customer_relationship_verified"] is False
    assert result["diagnostic_available"] is False
    requirement = result["diagnostic_evidence_requirements"][0]
    assert requirement["status"] == "BINDING_PRESENT_BUT_NOT_CUSTOMER"
    assert requirement["requirement_met"] is False


def test_customer_preview_rejects_binding_from_another_tenant_or_prospect():
    for field, value in [("tenant_id", TENANT_B), ("prospect_id", TENANT_B)]:
        binding = {
            "tenant_id": TENANT_A,
            "prospect_id": PROSPECT,
            "entity_id": "00000000-0000-0000-0000-000000000777",
            "binding_kind": "customer",
            "binding_evidence_ref": "signed-customer-contract:ref-77",
        }
        binding[field] = value
        repository = TenantRepository(TENANT_A, row(), binding=binding)
        with pytest.raises(RevenueCrmTransportError):
            build_btmi_customer_diagnostic_preview(
                repository,
                authenticated_tenant_id=TENANT_A,
                prospect_id=PROSPECT,
            )


def test_held_migration_exposes_only_minimal_binding_function():
    from pathlib import Path

    sql = Path(
        "migrations/empiredb/076_crm_prospect_binding_evidence_reader_held.sql"
    ).read_text().lower()
    assert "prepared only" in sql
    assert "security definer" in sql
    assert "set search_path = ''" in sql
    assert "public.empire_current_tenant_id()" in sql
    assert "public.empire_crm_prospect_authorized(p_prospect_id) is true" in sql
    assert "crm076_trusted_prospect_authorizer_required" in sql
    assert "p.prosecdef is true" in sql
    assert "not rolcreatedb and not rolcreaterole" in sql
    assert "not rolinherit and not rolreplication" in sql
    assert "crm076_migrator_privileged_role_membership" in sql
    assert "pg_catalog.pg_has_role(" in sql
    assert "owner.rolname='empiredb_migrator'" in sql
    assert "binding.binding_kind" in sql
    assert "binding.evidence_ref" in sql
    assert "count(*)" in sql
    assert "to empire_revenue_crm_reader" in sql
    assert "from public, empiredb_app" in sql
    assert "grant select" not in sql
    assert "insert into public.tenant_business_entity_bindings" not in sql
    assert "update public.tenant_business_entity_bindings" not in sql
    assert "delete from public.tenant_business_entity_bindings" not in sql

def test_api_requires_server_authenticated_tenant_and_ignores_header_spoof():
    repository = TenantRepository(TENANT_A, row())
    client = client_for(repository, trusted_tenant=TENANT_A)
    response = client.get(
        f"/v1/revenue-crm/prospects/{PROSPECT}/business-diagnostic-preview",
        headers={"X-Tenant-ID": TENANT_B},
    )
    assert response.status_code == 200
    assert response.json()["status"] == (
        "HOLD_CUSTOMER_RELATIONSHIP_AND_DIAGNOSTIC_EVIDENCE"
    )
    assert response.json()["source_record"]["record_ref"].startswith(
        f"empiredb:revenue_crm_prospects:{TENANT_A}:"
    )
    assert repository.calls == [PROSPECT]


def test_api_rejects_unauthenticated_request_before_customer_read():
    repository = TenantRepository(TENANT_A, row())
    response = client_for(repository, trusted_tenant=None).get(
        f"/v1/revenue-crm/prospects/{PROSPECT}/business-diagnostic-preview",
        headers={"X-Tenant-ID": TENANT_A},
    )
    assert response.status_code == 401
    assert repository.calls == []


def test_api_rejects_mismatched_server_principal_before_customer_read():
    repository = TenantRepository(TENANT_A, row())
    response = client_for(repository, trusted_tenant=TENANT_B).get(
        f"/v1/revenue-crm/prospects/{PROSPECT}/business-diagnostic-preview"
    )
    assert response.status_code == 503
    assert repository.calls == []


def test_api_does_not_disclose_out_of_tenant_or_missing_records():
    repository = TenantRepository(TENANT_A, None)
    response = client_for(repository, trusted_tenant=TENANT_A).get(
        f"/v1/revenue-crm/prospects/{PROSPECT}/business-diagnostic-preview"
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "customer_record_not_found_or_out_of_scope"


def test_api_rejects_non_uuid_record_identifier():
    repository = TenantRepository(TENANT_A, row())
    response = client_for(repository, trusted_tenant=TENANT_A).get(
        "/v1/revenue-crm/prospects/not-a-uuid/business-diagnostic-preview"
    )
    assert response.status_code == 422
    assert repository.calls == []
