"""Read-only BTMI business-diagnostics adapter over the existing Opportunity Factory.

This first adapter evaluates a supplied, evidence-referenced opportunity packet.
It does not fetch tenant data, contact buyers, mutate commercial records, invoke
models, recognise revenue, or authorise implementation.
"""
from __future__ import annotations

from typing import Any, Mapping

from empire_os.opportunity_factory import OpportunityCandidate, assess_opportunity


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

    refs = raw.get("evidence_refs")
    if not isinstance(refs, (list, tuple)):
        raise ValueError("btmi_diagnostic_evidence_refs_required")
    evidence_refs = tuple(
        str(ref).strip() for ref in refs if str(ref).strip()
    )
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
