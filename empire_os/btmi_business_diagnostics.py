"""Read-only BTMI diagnostics using existing EmpireOS components.

The role worker screens caller-supplied opportunity packets through Opportunity
Factory and does not fetch tenant data. A separate authenticated CRM preview
reads one tenant-scoped prospect projection and a minimal unique-binding
projection, then holds because the provenance reference is not independently
verified and diagnostic evidence remains incomplete. Neither path contacts
buyers, mutates commercial records, invokes models or authorises work.
"""
from __future__ import annotations

import math
from typing import Any, Mapping
from uuid import UUID

from empire_os.revenue_crm_transport import (
    PostgresRevenueCrmRepository, RevenueCrmTransportError,
)
from empire_os.opportunity_factory import OpportunityCandidate, assess_opportunity


STRING_FIELDS = {
    "opportunity_key", "niche", "trigger", "offer_key", "distribution_path",
}
SCORE_FIELDS = {
    "buyer_intent", "demand", "urgency", "margin_potential",
    "distribution_strength", "data_advantage", "fulfilment_readiness",
    "build_complexity",
}
CANDIDATE_FIELDS = {
    "opportunity_key",
    "niche",
    "trigger",
    "offer_key",
    "distribution_path",
    "evidence_refs",
    "buyer_intent",
    "demand",
    "urgency",
    "margin_potential",
    "distribution_strength",
    "data_advantage",
    "fulfilment_readiness",
    "build_complexity",
}


def assess_btmi_business_diagnostic(
    intelligence_request: Mapping[str, Any],
) -> dict[str, Any]:
    """Assess one supplied opportunity packet; preserve unknowns and evidence."""
    if not isinstance(intelligence_request, Mapping):
        raise ValueError("btmi_diagnostic_request_required")
    packet = intelligence_request.get("btmi_business_diagnostics")
    if not isinstance(packet, Mapping):
        raise ValueError("btmi_business_diagnostics_packet_required")
    if packet.get("assessment_type") != "opportunity_viability":
        raise ValueError("btmi_diagnostic_assessment_type_unsupported")

    raw = packet.get("candidate")
    if not isinstance(raw, Mapping):
        raise ValueError("btmi_diagnostic_candidate_required")
    if set(raw) != CANDIDATE_FIELDS:
        raise ValueError("btmi_diagnostic_candidate_schema_mismatch")

    for key in STRING_FIELDS:
        if not isinstance(raw.get(key), str) or not raw[key].strip():
            raise ValueError(f"btmi_diagnostic_{key}_invalid")
    for key in SCORE_FIELDS:
        value = raw.get(key)
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(float(value))
        ):
            raise ValueError(f"btmi_diagnostic_{key}_invalid")
    refs = raw.get("evidence_refs")
    if (
        not isinstance(refs, (list, tuple))
        or any(not isinstance(ref, str) or not ref.strip() for ref in refs)
    ):
        raise ValueError("btmi_diagnostic_evidence_refs_required")
    evidence_refs = tuple(ref.strip() for ref in refs)
    if len(set(evidence_refs)) < 2:
        raise ValueError("btmi_diagnostic_requires_two_distinct_evidence_refs")
    candidate_data = dict(raw)
    candidate_data["evidence_refs"] = evidence_refs
    candidate = OpportunityCandidate(**candidate_data)
    assessment = assess_opportunity(candidate)

    return {
        "schema_version": "empire.btmi.business-diagnostics.v1",
        "adapter": "btmi_business_diagnostics_opportunity_factory",
        "role": "business_diagnostics",
        "target_component": "opportunity_factory",
        "assessment_type": "opportunity_viability",
        "mode": "OBSERVE",
        "assessment": assessment.as_dict(),
        "decision_semantics": "unverified_screening_recommendation_only",
        "next_event_is_not_dispatched": True,
        "evidence_refs": list(dict.fromkeys(candidate.evidence_refs)),
        "evidence_source": "caller_supplied_packet",
        "evidence_reference_count": len(set(candidate.evidence_refs)),
        "evidence_references_independently_verified": False,
        "score_inputs_source": "caller_supplied_unverified",
        "score_inputs_independently_verified": False,
        "revenue_verified": False,
        "tenant_data_accessed": False,
        "customer_data_mutated": False,
        "external_execution_performed": False,
        "model_invoked": False,
        "implementation_authorised": False,
        "execution_authority": "none",
    }


def build_btmi_customer_diagnostic_preview(
    repository: PostgresRevenueCrmRepository,
    *,
    authenticated_tenant_id: str,
    prospect_id: str,
) -> dict[str, Any]:
    """Read tenant-authorised CRM and binding projections; hold diagnosis.

    The existing CRM view provides the tenant-scoped prospect projection; the
    restricted binding reader provides one unique active relationship kind and
    provenance reference when available. Neither proves the reference itself,
    customer objectives, financial or operational performance, or lawful
    processing scope. Return a minimal source snapshot and explicit evidence
    hold; never score or infer customer performance.
    """
    if not isinstance(repository, PostgresRevenueCrmRepository):
        raise ValueError("btmi_customer_authenticated_crm_repository_required")
    try:
        tenant = str(UUID(str(authenticated_tenant_id)))
        prospect = str(UUID(str(prospect_id)))
    except (TypeError, ValueError, AttributeError) as exc:
        raise ValueError("btmi_customer_canonical_identity_required") from exc
    if tenant != authenticated_tenant_id or repository.tenant_id != tenant:
        raise RevenueCrmTransportError("authenticated CRM tenant scope mismatch")

    row = repository.prospect(prospect)
    if row is None:
        raise LookupError("btmi_customer_record_not_found_or_out_of_scope")
    if not isinstance(row, Mapping):
        raise RevenueCrmTransportError("canonical CRM customer record invalid")
    if (
        str(row.get("tenant_id") or "") != tenant
        or str(row.get("prospect_id") or "") != prospect
    ):
        raise RevenueCrmTransportError("canonical CRM customer scope mismatch")

    business_name = row.get("business_name")
    niche = row.get("niche")
    metro = row.get("metro")
    prospect_status = row.get("prospect_status")
    for value in (business_name, niche, metro, prospect_status):
        if not isinstance(value, str) or not value.strip():
            raise RevenueCrmTransportError("canonical CRM business identity incomplete")

    binding = repository.prospect_binding_evidence(prospect)
    if binding is not None and (
        not isinstance(binding, Mapping)
        or str(binding.get("tenant_id") or "") != tenant
        or str(binding.get("prospect_id") or "") != prospect
    ):
        raise RevenueCrmTransportError("canonical CRM binding evidence scope mismatch")
    binding_kind = binding.get("binding_kind") if binding else None
    binding_evidence_ref = binding.get("binding_evidence_ref") if binding else None
    binding_entity_id = binding.get("entity_id") if binding else None
    if binding is not None:
        try:
            binding_entity_id = str(UUID(str(binding_entity_id)))
        except (TypeError, ValueError, AttributeError) as exc:
            raise RevenueCrmTransportError("canonical CRM binding entity identity invalid") from exc
    if binding is not None and (
        binding_kind not in {"owned", "managed", "customer", "prospect"}
        or not isinstance(binding_evidence_ref, str)
        or not binding_evidence_ref.strip()
    ):
        raise RevenueCrmTransportError("canonical CRM binding evidence incomplete")

    record_ref = (
        f"empiredb:revenue_crm_prospects:{tenant}:{prospect}"
    )

    # Preserve CRM journey observations as operational context only. These
    # describe Empire's prospect/sales/fulfilment pipeline, not the customer's
    # own business performance, and must never satisfy diagnostic evidence.
    def observed_stage(prefix: str, record_id: Any, state: Any, observed_at: Any):
        canonical_id = str(record_id or "").strip()
        if not canonical_id:
            return None
        return {
            # This is an identifier copied from the CRM projection, not a
            # separately fetched or verified source-record reference.
            "source_projection": "canonical_revenue_crm_prospects",
            "record_key": canonical_id,
            "underlying_source_record_read": False,
            "record_identity_independently_verified": False,
            "state": str(state).strip() if state is not None else None,
            "observed_at": (
                observed_at.isoformat()
                if hasattr(observed_at, "isoformat")
                else str(observed_at).strip() if observed_at is not None else None
            ),
        }

    observed_commercial_context = {
        "classification": "empire_crm_pipeline_context_not_customer_performance",
        "prospect_status": prospect_status.strip(),
        "empire_offer_pipeline_economics": {
            "classification": "empire_proposed_or_expected_deal_value_not_customer_financial_performance",
            "price_cents": row.get("price_cents"),
            "deal_probability": row.get("deal_probability"),
            "recognised_customer_revenue": None,
            "realised_customer_gross_profit": None,
            "source_is_customer_financial_performance": False,
        },
        "conversation": observed_stage(
            "empire_conversations",
            row.get("conversation_id"),
            row.get("conversation_state"),
            row.get("conversation_updated_at"),
        ),
        "closer_case": observed_stage(
            "closer_cases",
            row.get("closer_case_id"),
            row.get("closer_state"),
            row.get("closer_updated_at"),
        ),
        "fulfilment_order": observed_stage(
            "fulfilment_orders",
            row.get("fulfilment_order_id"),
            row.get("fulfilment_state"),
            row.get("fulfilment_updated_at"),
        ),
        "buyer_capacity": {
            "classification": "lead_buyer_counterparty_supply_signal_not_customer_outcome",
            "buyer_id": str(row.get("buyer_id")).strip() if row.get("buyer_id") else None,
            "activation_state": (
                str(row.get("buyer_activation_state")).strip()
                if row.get("buyer_activation_state") is not None else None
            ),
            "available_capacity": row.get("buyer_available_capacity"),
            "verified_at": (
                row.get("buyer_capacity_verified_at").isoformat()
                if hasattr(row.get("buyer_capacity_verified_at"), "isoformat")
                else str(row.get("buyer_capacity_verified_at")).strip()
                if row.get("buyer_capacity_verified_at") is not None else None
            ),
        },
        "source_is_customer_operational_performance": False,
        "independent_sources_verified": False,
        "satisfies_diagnostic_evidence_gate": False,
    }
    # Make every missing diagnostic prerequisite explicit to downstream
    # reviewers. A present CRM field or binding reference is not admitted as
    # independent evidence, and no requirement is marked satisfied here.
    evidence_requirements = [
        {
            "domain": "customer_relationship",
            "status": (
                "CUSTOMER_BINDING_REFERENCE_PRESENT_UNVERIFIED"
                if binding_kind == "customer"
                else (
                    "BINDING_PRESENT_BUT_NOT_CUSTOMER"
                    if binding is not None
                    else "BINDING_NOT_FOUND_OR_AMBIGUOUS"
                )
            ),
            "source": "tenant_scoped_prospect_binding_projection",
            "independently_verified": False,
            "requirement_met": False,
            "required_evidence": (
                "Independent verification of the customer agreement, "
                "counterparty identity, scope and binding provenance."
            ),
        },
        {
            "domain": "business_identity",
            "status": "CRM_IDENTITY_PRESENT_NOT_INDEPENDENTLY_VERIFIED",
            "source": "canonical_revenue_crm_prospects",
            "independently_verified": False,
            "requirement_met": False,
            "required_evidence": (
                "Independent business identity and source-provenance evidence."
            ),
        },
        {
            "domain": "financial_performance",
            "status": "NOT_SUPPLIED_TO_DIAGNOSTIC_PREVIEW",
            "source": None,
            "independently_verified": False,
            "requirement_met": False,
            "required_evidence": (
                "Current customer-level financial records reconciled to "
                "authoritative ledger, payment, settlement, refund and "
                "recognised-event sources."
            ),
        },
        {
            "domain": "operational_performance",
            "status": "NOT_SUPPLIED_TO_DIAGNOSTIC_PREVIEW",
            "source": None,
            "independently_verified": False,
            "requirement_met": False,
            "required_evidence": (
                "Current customer-level operational records with defined "
                "coverage, timestamps, baselines and outcome measures."
            ),
        },
        {
            "domain": "customer_objectives",
            "status": "NOT_SUPPLIED_TO_DIAGNOSTIC_PREVIEW",
            "source": None,
            "independently_verified": False,
            "requirement_met": False,
            "required_evidence": (
                "Customer-acknowledged objectives, success measures and "
                "approved diagnostic scope."
            ),
        },
        {
            "domain": "lawful_processing_scope",
            "status": "NOT_SUPPLIED_TO_DIAGNOSTIC_PREVIEW",
            "source": None,
            "independently_verified": False,
            "requirement_met": False,
            "required_evidence": (
                "Documented lawful processing basis, purpose, data categories, "
                "retention and permitted access for this diagnostic."
            ),
        },
    ]
    blocking_domains = [
        item["domain"] for item in evidence_requirements
        if not item["requirement_met"]
    ]
    # Inventory existing source contracts without opening additional data
    # paths. These are candidate capabilities, not admitted customer evidence.
    diagnostic_source_availability = {
        "customer_identity_join": {
            "status": "NO_CANONICAL_BUYER_TO_BUSINESS_ENTITY_MAPPING",
            "inspection_mode": "SOURCE_CODE_INVENTORY_ONLY",
            "schema_evidence": {
                "canonical_business_identity": (
                    "business_entities plus prospect_entity_links "
                    "(migrations/empiredb/001_identity_layer.sql)"
                ),
                "tenant_scope": (
                    "tenant_business_entity_bindings "
                    "(migrations/empiredb/037_tenant_business_entity_bindings.sql)"
                ),
                "buyer_tenant_scope": (
                    "buyers.org_id via empire_current_tenant_id() "
                    "(migrations/empiredb/018_tenant_context_foundation.sql)"
                ),
                "crm_read_boundary": (
                    "migration 040 authorises prospect reads through canonical "
                    "entity bindings and buyer reads separately through org_id"
                ),
                "allocation_relationship": (
                    "fulfilment_orders.buyer_id plus prospect_id records lead "
                    "allocation, not the buyer's own business identity"
                ),
            },
            "candidate_stage_relationships": [
                {
                    "source": "migrations/empiredb/010_buyer_review_scout_parity.sql:buyer_scout_candidates",
                    "fields": [
                        "canonical_buyer_id",
                        "canonical_prospect_id",
                    ],
                    "status": "CANDIDATE_RECONCILIATION_NOT_CANONICAL_ENTITY_BINDING",
                    "limitations": [
                        "no entity_id or tenant_id on the candidate row",
                        "candidate reconciliation is not an independently verified buyer-to-business ownership relationship",
                    ],
                },
                {
                    "source": "migrations/empiredb/010_buyer_review_scout_parity.sql:buyer_candidate_reviews",
                    "fields": [
                        "prospect_id",
                        "entity_id",
                    ],
                    "status": "PROSPECT_REVIEW_ASSOCIATION_NOT_BUYER_BINDING",
                    "limitations": [
                        "no buyer_id or tenant_id on the review row",
                        "reviewed entity is attached to the prospect under review, not proven to be the buyer organisation",
                    ],
                },
            ],
            "contextual_buyer_entity_relationships": [
                {
                    "source": "migrations/empiredb/012_closer_commercial_evidence_parity.sql:closer_cases",
                    "fields": [
                        "buyer_id",
                        "entity_id",
                        "prospect_id",
                        "outbound_intent_id",
                        "reply_id",
                    ],
                    "status": "CLOSER_CASE_CONTEXT_NOT_BUYER_OWNERSHIP",
                    "limitations": [
                        "the row is anchored to an outbound intent and reply",
                        "the buyer/entity co-reference records a commercial case context, not legal ownership or management",
                        "no tenant_id or independently verified buyer-to-entity evidence is defined on the row",
                    ],
                },
                {
                    "source": "migrations/empiredb/015_active_runtime_schema_parity.sql:empire_conversations",
                    "fields": [
                        "buyer_id",
                        "entity_id",
                        "prospect_id",
                        "closer_case_id",
                    ],
                    "status": "CONVERSATION_CONTEXT_NOT_BUYER_OWNERSHIP",
                    "limitations": [
                        "the row is a conversation participant/context record",
                        "co-presence of buyer_id and entity_id does not establish that the buyer owns or manages the entity",
                        "no tenant_id or verified ownership evidence is defined on the row",
                    ],
                },
                {
                    "source": "migrations/empiredb/012_closer_commercial_evidence_parity.sql:commercial_evidence_registry",
                    "fields": [
                        "buyer_id",
                        "closer_case_id",
                        "fulfilment_order_id",
                    ],
                    "status": "COMMERCIAL_EVIDENCE_LINEAGE_NOT_BUYER_ENTITY_BINDING",
                    "limitations": [
                        "buyer commercial evidence can be associated with a closer case or fulfilment order",
                        "the registry has no entity_id or tenant_id field",
                        "an indirect closer-case join inherits case context and does not prove buyer ownership",
                    ],
                },
            ],
            "buyer_base_identity_fields": [
                "buyer_name",
                "email",
                "contact_name",
                "org_id",
            ],
            "buyer_base_identity_limitations": [
                "the inspected canonical buyers table does not define a legal entity identifier, company registration number, verified company domain, or entity_id",
                "org_id is tenant scope and must not be interpreted as the buyer's legal business entity",
            ],
            "buyer_identity_reconciliation": {
                "status": "EMAIL_DOMAIN_HEURISTIC_NOT_LEGAL_IDENTITY",
                "source": "empire_os/buyer_scout_reconciliation.py",
                "matching_rule": (
                    "candidate website host equals a non-free email domain "
                    "from buyers.email"
                ),
                "result_label": "EXISTING_CANONICAL_BUYER",
                "admissible_as_legal_entity_binding": False,
                "limitations": [
                    "the match does not inspect company registration, legal name, contract counterparty, signatory authority, or buyer ownership",
                    "a corporate email domain is not proof that the sender represents the legal entity",
                ],
            },
            "buyer_review_readiness": {
                "source": "empire_os/buyer_scout_review_readiness.py",
                "status": "EXTERNAL_CANDIDATE_REVIEW_GATE_NOT_BUYER_ENTITY_BINDING",
                "rules": [
                    "new external candidate review requires canonical_buyer_id to be null",
                    "official registry name must corroborate first-party site business name",
                    "review readiness is a research holding gate, not buyer legal identity verification",
                ],
            },
            "official_registry_identity": {
                "source": "empire_os/companies_house_identity.py",
                "status": "EXACT_UK_REGISTRY_OBSERVATION_AVAILABLE_BUYER_AUTHORITY_UNPROVEN",
                "capabilities": [
                    "separate exact Companies House company-number lookup with returned identifier equality check",
                    "timestamped registered legal name, current status and SHA-256 response digest",
                    "legacy company-name fuzzy search remains an officer-research seed",
                ],
                "limitations": [
                    "exact registry identity does not prove the Empire buyer record is that legal counterparty",
                    "registry and officer observations do not prove signatory authority",
                    "no US or other jurisdiction exact registry adapter is established",
                ],
            },
            "buyer_entity_evidence_verification": {
                "source": "empire_os/buyer_entity_evidence.py",
                "status": "ED25519_AND_CANONICAL_HMAC_PRINCIPAL_READER_AND_DERIVATION_DEFINED_NOT_PROVISIONED",
                "capabilities": [
                    "digest-bound packet for exact registry, canonical entity, buyer-specific executed agreement, signatory authority and first-party domain evidence",
                    "exact buyer/entity/registration/name checks and timestamp freshness/validity gates",
                    "attestation must bind the exact packet digest and legal contracting-entity scope",
                    "reviewer and collector must resolve to different verified human principals through the trusted principal resolver",
                ],
                "limitations": [
                    "no trusted reviewer public keys, key lifecycle, active legal reviewer membership, HMAC key, principal records, writer or production resolver are provisioned; migrations 041, 078 and 079 remain held",
                    "the verifier now requires the canonical EmpireDbHumanPrincipalReader for both reviewer and collector, with distinct verified HMAC-SHA256 principal identities and separate immutable evidence references; migration 079 and its EXECUTE grant remain held",
                    "the existing GTM reviewer authority bundle provides reviewer principal hashes only and contains no evidence-collector principal mapping; the canonical membership HMAC reader is the intended shared source for both roles",
                    "unit tests prove Ed25519 signature validation with ephemeral keys; they do not establish production trust anchors or key custody",
                    "packet evidence and source assertions require independent review; no caller-supplied verified flag is trusted",
                    "legal buyer identity does not establish a BTMI customer mandate or lawful data-processing scope",
                ],
            },
            "reviewer_authority_source": {
                "source": "empire_os/saas_scale.py:ROLE_PERMISSIONS and empire_os/revenue_crm_signed_auth.py",
                "status": "ROLE_DECLARED_SOURCE_ONLY_MIGRATION_078_HELD_NOT_PROVISIONED",
                "existing_reviewer_role": "gtm_research_reviewer",
                "existing_reviewer_permission": "gtm:independent-research-review",
                "dedicated_reviewer_role": "legal_identity_reviewer",
                "dedicated_reviewer_permission": "buyer_entity_contracting_binding",
                "membership_authority_adapter": "BuyerEntityCanonicalReviewerMembership",
                "membership_source": "EmpireDbCrmMembershipReader",
                "membership_foundation_migration": "041_crm_membership_authority.sql",
                "membership_migration": "078_legal_identity_reviewer_membership_role_held.sql",
                "human_principal_migration": "079_membership_human_principal_reader_held.sql",
                "human_principal_reader": "EmpireDbHumanPrincipalReader",
                "hmac_derivation": "derive_tenant_scoped_human_principal_hmac",
                "hmac_key_delivery_pattern": "systemd_LoadCredential_pattern_existing_no_unit_or_key_provisioned",
                "human_principal_independence": "CANONICAL_HMAC_MEMBERSHIP_READER_DEFINED_MIGRATION_079_HELD",
                "limitations": [
                    "the existing research reviewer permission is not legal counterparty or signatory-authority approval",
                    "owner/admin permissions are not a substitute for a dedicated legal identity review scope",
                    "the dedicated legal_identity_reviewer role and buyer_entity_contracting_binding permission are declared in source only; migration 078 is held and unapplied",
                    "no legal reviewer membership, identity, signing key, credential or production authority is provisioned",
                    "reviewer and collector human-principal independence remains unproven until HMAC key custody, verified membership principal records and the migration 079 reader grant are provisioned; signed approval cannot admit the binding without them",
                    "the role has no CRM read, admin, member-management or operational permission",
                    "do not broaden existing tenant roles or reuse GTM research review as legal approval",
                ],
            },
            "first_party_identity_bridge": {
                "source": "empire_os/buyer_scout_canonical_person_bridge.py",
                "status": "PROSPECT_TO_ENTITY_AND_PERSON_BRIDGE_NOT_BUYER_LINK",
                "capabilities": [
                    "reuses canonical prospect and prospect_entity_links",
                    "corroborates first-party website and person-bound contact evidence",
                ],
                "limitations": [
                    "the bridge resolves a prospect entity and person; it does not create or verify a buyer_id-to-entity_id relationship",
                ],
            },
            "tenant_entity_binding": {
                "source": "migrations/empiredb/037_tenant_business_entity_bindings.sql",
                "status": "TENANT_TO_ENTITY_SCOPE_ONLY",
                "fields": [
                    "tenant_id",
                    "entity_id",
                    "binding_kind",
                    "evidence_ref",
                    "active",
                    "valid_from",
                    "valid_until",
                ],
                "binding_kinds": [
                    "owned",
                    "managed",
                    "customer",
                    "prospect",
                    "observed",
                ],
                "limitations": [
                    "the binding has no buyer_id and cannot identify which buyer record is related to an entity",
                    "a tenant/entity scope binding does not by itself prove a BTMI customer mandate or permission to process customer data",
                ],
            },
            "revenue_crm_buyer_projection": {
                "source": "migrations/empiredb/040_revenue_crm_tenant_reader_views.sql",
                "status": "TENANT_SCOPED_BUYER_VIEW_WITHOUT_ENTITY_LINK",
                "fields": [
                    "tenant_id",
                    "buyer_id",
                    "buyer_name",
                    "niche",
                    "metro",
                    "buyer_status",
                ],
                "limitations": [
                    "the view scopes buyers through org_id and empire_current_tenant_id()",
                    "the buyer projection has no entity_id and remains separate from the prospect/entity projection",
                ],
            },
            "minimum_safe_extension": {
                "status": "SOURCE_CONTRACT_AND_HELD_SCHEMA_PREPARED",
                "canonical_entity_owner": "existing business_entities",
                "missing_relationship": "tenant_id + buyer_id + entity_id + relationship_kind + verified evidence provenance + effective validity",
                "relationship_kind_initial_scope": "contracting_entity",
                "evidence_requirements": [
                    "exact legal registration identifier and jurisdiction from an authoritative registry",
                    "exact registered legal name and current registry status",
                    "buyer-specific executed agreement or equivalent authoritative counterparty record naming the same legal entity",
                    "independently verified authority of the signatory or authorised representative",
                    "first-party domain and existing canonical entity identity corroboration",
                    "immutable evidence reference, verifier identity, verification time, and effective validity",
                ],
                "read_boundary": [
                    "derive tenant from the authenticated database session, never a client-supplied tenant ID",
                    "require buyers.org_id to equal that authenticated tenant",
                    "require the entity to have a current tenant_business_entity_bindings scope record",
                    "expose only a narrow tenant-scoped reader; no raw cross-tenant binding grants",
                    "reject missing, stale, conflicting, or multiple active contracting-entity bindings",
                ],
                "diagnostic_boundary": [
                    "a buyer legal-entity link is not proof that the entity is a BTMI customer",
                    "require a separate verified customer mandate and lawful data-processing scope before customer diagnostics",
                    "never join lead recipient or intermediary records to downstream customer entities",
                ],
                "implementation_authority": "held_source_only_no_migration_application_or_database_write",
            },
            "canonical_buyer_entity_link_found": False,
            "tenant_entity_binding_to_buyer_link_found": False,
            "lead_allocation_is_customer_identity_evidence": False,
            "customer_identity_join_admitted": False,
            "limitations": [
                "no buyer.entity_id or canonical buyer-to-entity mapping was found in inspected EmpireDB migrations",
                "prospect_entity_links identifies a source prospect, not the buyer organisation",
                "buyers.org_id proves tenant scope, not canonical business entity identity",
                "Buyer Scout canonical-buyer reconciliation currently matches a candidate website domain to a non-free buyers.email domain; this is a reconciliation hint, not legal identity evidence",
                "Companies House integration supplies officer research seeds but does not currently establish the buyer record's contracting legal entity or signatory authority",
                "joining a buyer to a prospect through a fulfilment order would confuse lead recipient with the lead business",
                "no live database was inspected and no runtime mapping absence is asserted",
            ],
        },
        "financial_performance": {
            "status": "NO_ADMISSIBLE_CUSTOMER_FINANCE_READER",
            "existing_candidates": [
                {
                    "component": "predictive_revenue_canonical_reader",
                    "source_contract": "migrations/empiredb/051_predictive_revenue_event_reader_held.sql",
                    "status": "PREPARED_ONLY_DEDICATED_ROLE_NOT_PROVISIONED",
                    "coverage": "single recognised event/order match",
                    "limitations": [
                        "not a complete customer ledger",
                        "no full-period event census",
                        "no settlement/refund/reversal finality",
                        "no customer gross-profit calculation",
                    ],
                },
                {
                    "component": "predictive_revenue_tenant_order_cohort",
                    "source_contract": "migrations/empiredb/069_predictive_revenue_tenant_order_cohort_held.sql",
                    "status": "PREPARED_ONLY_DEDICATED_LOGIN_NOT_PROVISIONED",
                    "coverage": "bounded buyer-owned order counts and present-state classifications",
                    "limitations": [
                        "not a customer ledger or recognised revenue statement",
                        "does not return canonical business entity ID or tenant binding provenance",
                        "historical order state at the window end is not verified",
                        "settled cash and refunds are not independently verified",
                    ],
                },
                {
                    "component": "predictive_direct_bsc_cash_candidate",
                    "source_contract": "migrations/empiredb/067_predictive_direct_bsc_cash_candidate_held.sql",
                    "status": "PREPARED_ONLY_DEDICATED_LOGIN_NOT_PROVISIONED",
                    "coverage": "explicitly selected direct BSC transfer candidates for up to eight buyer-owned orders",
                    "limitations": [
                        "candidate transfer evidence is not finance-confirmed collected cash",
                        "refund finality and complete refund census are not verified",
                        "does not return canonical business entity ID or tenant binding provenance",
                        "not a customer-wide financial ledger",
                    ],
                },
                {
                    "component": "predictive_revenue_reversal_signals",
                    "source_contract": "migrations/empiredb/068_predictive_revenue_operational_reversal_signals_held.sql",
                    "status": "PREPARED_ONLY_DEDICATED_LOGIN_NOT_PROVISIONED",
                    "coverage": "per-order refunded-like and failed/rejected delivery outcome counts",
                    "limitations": [
                        "operational delivery signals are not monetary refunds or chargebacks",
                        "full refund census and net cash earned are not verified",
                        "does not return canonical business entity ID or tenant binding provenance",
                    ],
                },
                {
                    "component": "paid_search_fulfilment_reader",
                    "status": "EXISTING_DEDICATED_ROLE_READBACK_NOT_CUSTOMER_LEDGER",
                    "coverage": "one paid-search fulfilment order and linked payment evidence",
                    "limitations": [
                        "not a customer-wide financial statement",
                        "does not establish complete settlement/refund history",
                        "does not establish customer recognised revenue or gross profit",
                    ],
                },
                {
                    "component": "economic_signal_reader",
                    "status": "TENANT_SCOPED_OBSERVED_SIGNALS_BINDING_KIND_UNKNOWN",
                    "coverage": "revenue-leak, idle-asset, market-gap and idle-waste signals",
                    "limitations": [
                        "not ledger transactions or recognised customer revenue",
                        "reader returns binding_kind as unknown",
                        "empty results do not prove entity binding",
                    ],
                },
                {
                    "component": "revenue_pulse",
                    "status": "INTERNAL_AGGREGATE_SNAPSHOT_NOT_CUSTOMER_LEDGER",
                    "coverage": "Empire-level aggregate revenue and fulfilment observations",
                    "limitations": [
                        "not customer-level ledger custody",
                        "not an authoritative complete-day event census",
                    ],
                },
            ],
            "customer_evidence_admitted": False,
        },
        "operational_performance": {
            "status": "NO_ADMISSIBLE_CUSTOMER_OPERATIONS_READER",
            "existing_candidates": [
                {
                    "component": "paid_search_fulfilment_reader",
                    "status": "SINGLE_ORDER_READBACK_NOT_CUSTOMER_OPERATIONS",
                    "coverage": "one order state and delivery target",
                    "limitations": [
                        "not a customer-wide service or operational KPI series",
                        "no baseline, period coverage or customer outcome census",
                    ],
                },
                {
                    "component": "predictive_revenue_reversal_signals",
                    "source_contract": "migrations/empiredb/068_predictive_revenue_operational_reversal_signals_held.sql",
                    "status": "PREPARED_ONLY_PER_ORDER_OPERATIONAL_SIGNALS",
                    "coverage": "selected-order delivery outcome classifications",
                    "limitations": [
                        "dedicated login is not provisioned",
                        "not a customer-wide operational KPI series or outcome census",
                        "does not return canonical business entity ID or tenant binding provenance",
                        "does not verify monetary reversals or net cash",
                    ],
                },
                {
                    "component": "revenue_crm_customer_success",
                    "status": "READINESS_ROUTER_ONLY_CALLER_SUPPLIED_EVIDENCE",
                    "coverage": "retention/expansion evidence completeness and freshness checks",
                    "limitations": [
                        "does not retrieve underlying buyer, payment, fulfilment or outcome records",
                        "evidence references and booleans are supplied by caller",
                    ],
                },
                {
                    "component": "canonical_revenue_crm_prospects",
                    "status": "EMPIRE_PIPELINE_PROJECTION_ONLY",
                    "coverage": "prospect and Empire sales/fulfilment stage context",
                    "limitations": [
                        "not the customer's operational performance",
                        "underlying journey records are not read by this preview",
                    ],
                },
            ],
            "customer_evidence_admitted": False,
        },
        "inspection_mode": "SOURCE_CODE_INVENTORY_ONLY",
        "live_database_inspected": False,
        "customer_records_read": False,
        "source_custody_independently_verified": False,
        "satisfies_diagnostic_evidence_gate": False,
    }
    return {
        "schema_version": "empire.btmi.customer-diagnostic-preview.v2",
        "adapter": "btmi_customer_diagnostic_crm_evidence_preview",
        "role": "business_diagnostics",
        "mode": "OBSERVE",
        "status": "HOLD_CUSTOMER_RELATIONSHIP_AND_DIAGNOSTIC_EVIDENCE",
        "diagnostic_available": False,
        "assessment": None,
        "customer_record": {
            "business_name": business_name.strip(),
            "niche": niche.strip(),
            "metro": metro.strip(),
            "crm_status": prospect_status.strip(),
        },
        "source_record": {
            "source": "canonical_revenue_crm_prospects",
            "record_ref": record_ref,
            "tenant_scope": "authenticated_crm_principal_and_database_session",
            "tenant_relationship": "authorised_by_existing_tenant_scoped_crm_view",
            "binding_kind": binding_kind,
            "binding_entity_id": binding_entity_id,
            "binding_evidence_ref": binding_evidence_ref,
            "binding_lookup": "unique_active_tenant_scoped_binding" if binding is not None else "not_found_or_ambiguous",
            "binding_evidence_independently_verified": False,
        },
        "diagnostic_readiness": {
            "status": "HOLD_INDEPENDENT_EVIDENCE_INCOMPLETE",
            "requirement_count": len(evidence_requirements),
            "requirements_met_count": sum(
                item["requirement_met"] for item in evidence_requirements
            ),
            "independently_verified_requirement_count": sum(
                item["independently_verified"] for item in evidence_requirements
            ),
            "blocking_domains": blocking_domains,
            "diagnosis_available": False,
        },
        "diagnostic_evidence_requirements": evidence_requirements,
        "diagnostic_source_availability": diagnostic_source_availability,
        "observed_commercial_context": observed_commercial_context,
        "evidence_assessment": {
            "source_record_count": 1,
            "independent_sources_verified": False,
            "canonical_customer_binding_present": binding_kind == "customer",
            "customer_relationship_verified": False,
            "financial_performance_verified": False,
            "operational_performance_verified": False,
            "customer_objectives_verified": False,
            "lawful_processing_scope_verified": False,
            "revenue_verified": False,
        },
        "required_before_diagnosis": [
            "independent_review_of_canonical_customer_binding_and_provenance",
            "independent_business_identity_and_source_provenance",
            "current_financial_performance_evidence",
            "current_operational_performance_evidence",
            "customer_objectives_and_approved_diagnostic_scope",
            "documented_lawful_data_processing_basis",
        ],
        "tenant_data_accessed": True,
        "customer_data_mutated": False,
        "external_execution_performed": False,
        "model_invoked": False,
        "implementation_authorised": False,
        "execution_authority": "none",
    }
