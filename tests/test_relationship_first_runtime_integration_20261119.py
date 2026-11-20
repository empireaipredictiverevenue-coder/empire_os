"""Existing rapport-first and governor integration. No CRM, send or network."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from empire_os.business_contact_identity import POSTAL_ADDRESS
from empire_os.commercial_sales_director_outbound_review import sales_director_copy_digest
from empire_os.rapport_value_final_boundary import review_manual_email_draft
from empire_os.outbound_governor import OutboundGovernorPolicy, evaluate_outbound

NOW = datetime(2026, 11, 19, 16, 32, tzinfo=timezone.utc)
REF = "https://example.org/research/verified-source"
BODY = (
    "Hi Morgan,\n\n"
    "I noticed your team published a detailed update on battery material testing. "
    "The public methods section separates laboratory energy retention from "
    "longer-life conditions, which matters when comparing manufacturing readiness.\n\n"
    "One practical detail stood out: the published study describes a specific "
    "cell format and operating condition rather than claiming full-scale "
    "deployment. Source reference: " + REF + ".\n\n"
    "How does your team distinguish cell-level evidence from results that "
    "transfer reliably into production?\n\n"
    "Best,\nPhil\nFounder, Empire AI\n\n" + POSTAL_ADDRESS + "\n"
    "If you’d rather not hear from me, reply “opt out”."
)


def payload(body=BODY):
    return {
        "intent_id": "11111111-1111-4111-8111-111111111111",
        "channel": "email",
        "recipient": "research@verified-example.org",
        "subject": "A published battery testing distinction",
        "body_text": body,
        "status": "approved",
        "approved_at": (NOW - timedelta(minutes=4)).isoformat(),
        "approved_by": "founder-approved-record-for-unit-test",
        "expires_at": (NOW + timedelta(hours=2)).isoformat(),
        "actual_revenue": False,
    }


def context(**kwargs):
    base = {
        "suppressed": False, "review_ready": True, "outreach_ready": True,
        "bound_to_decision_maker": True, "contact_source": "official_site",
        "contact_confidence": 0.95, "company_score": 92, "provider_ready": True,
        "first_party_relevance_verified": True, "contact_history_checked": True,
        "prior_contact_outcome": "NO_PRIOR_CONTACT_VERIFIED",
        "smart_crm_suppression_checked": True, "sender_identity_verified": True,
        "first_party_evidence_ref": REF, "contact_history_checked_at": NOW.isoformat(),
    }
    return {**base, **kwargs}


def director_proof(review):
    return {
        "source": "empiredb_sales_director_review_v1",
        "verdict": "approved", "reviewer_role": "empire_sales_director_reviewer",
        "copy_current": True, "intent_id": review["intent_id"],
        "reviewed_at": (NOW - timedelta(minutes=6)).isoformat(),
        "expires_at": (NOW + timedelta(hours=1)).isoformat(),
        "copy_digest": sales_director_copy_digest(
            intent_id=review["intent_id"], recipient=review["recipient"],
            subject=review["subject"], body=review["body_text"],
        ),
    }


def evaluate(review, ctx, proof):
    with (
        patch("empire_os.outbound_governor.is_do_not_pursue_domain", return_value=False),
        patch("empire_os.outbound_governor.commercial_outbound_hold", return_value={"blocked": False}),
    ):
        return evaluate_outbound(
            review, ctx, sales_director_proof=proof, now=NOW,
            policy=OutboundGovernorPolicy(mode="OBSERVE"),
        )


def test_existing_manual_review_rejects_pitch_and_generic_first_contact():
    weak = BODY.replace(
        "I noticed your team", "I hope this email finds you well. I noticed your team"
    )
    reviewed = review_manual_email_draft(
        subject="Published battery study", body=weak, evidence_ref=REF
    )
    assert reviewed["approved_for_cold_content_review"] is False
    assert "GENERIC_AI_SALES_OPENING" in reviewed["blockers"]


def test_existing_manual_review_allows_quality_copy_without_send_authority():
    reviewed = review_manual_email_draft(
        subject="Published battery study", body=BODY, evidence_ref=REF
    )
    assert reviewed["approved_for_cold_content_review"] is True
    assert reviewed["send_authority"] == "none"
    assert reviewed["relationship_first_policy"].endswith("cold_intro.v1")


def test_no_history_receipt_holds_even_exact_founder_director_proof():
    record = payload()
    verdict = evaluate(record, context(contact_history_checked=False),
                       director_proof(record))
    assert verdict["decision"] == "ESCALATE"
    assert verdict["mutation_authorized"] is False
    assert "ORIGINAL_RELATIONSHIP_HISTORY_UNCHECKED" in verdict["checks"]["evidence_holds"]


def test_known_prior_contact_holds_even_copy_quality_and_director_proof():
    record = payload()
    verdict = evaluate(record, context(prior_contact_outcome="ALREADY_CONTACTED"),
                       director_proof(record))
    assert verdict["decision"] == "ESCALATE"
    assert verdict["mutation_authorized"] is False
    assert "PRIOR_CONTACT_OR_DUPLICATE_STATUS_REQUIRES_REVIEW" in verdict["checks"]["evidence_holds"]


def test_original_governor_retains_hard_suppression():
    record = payload()
    verdict = evaluate(record, context(suppressed=True), director_proof(record))
    assert verdict["decision"] == "HOLD"
    assert verdict["mutation_authorized"] is False
    assert "recipient_suppressed" in verdict["checks"]["hard_holds"]


def test_verified_context_and_exact_director_proof_still_observe_only():
    record = payload()
    verdict = evaluate(record, context(), director_proof(record))
    assert verdict["decision"] == "READY_FOR_SEND_GATE"
    assert verdict["mutation_authorized"] is False
    assert verdict["checks"]["relationship_first_copy_passed"] is True


def test_simulated_approval_without_sales_director_remains_blocked():
    record = payload()
    verdict = evaluate(record, context(), None)
    assert verdict["decision"] == "ESCALATE"
    assert "commercial_offer_review_unverified" in verdict["checks"]["evidence_holds"]
