"""Exact-copy Sales Director approval proof; no live mailbox or database."""
from datetime import datetime, timedelta, timezone
from copy import deepcopy

import pytest

from empire_os.outbound_governor import OutboundGovernorPolicy, evaluate_outbound
from empire_os.commercial_sales_director_outbound_review import (
    director_review_verified, sales_director_copy_digest,
)
from empire_os.business_contact_identity import POSTAL_ADDRESS

NOW = datetime(2026, 11, 16, 12, 0, tzinfo=timezone.utc)
ID = "11111111-1111-4111-8111-111111111111"


def record():
    return {
        "intent_id": ID, "channel": "email",
        "recipient": "buyer@example.com", "subject": "Qualified customer acquisition pilot",
        "body_text": ("We can deliver targeted, evidence-backed account research. "
                      "Discuss a scoped paid pilot? Reply opt out. " + POSTAL_ADDRESS),
        "status": "approved", "approved_by": "founder",
        "approved_at": (NOW - timedelta(minutes=3)).isoformat(),
        "expires_at": (NOW + timedelta(hours=1)).isoformat(),
        "actual_revenue": False,
    }


def context():
    return {
        "suppressed": False, "review_ready": True, "outreach_ready": True,
        "bound_to_decision_maker": True, "contact_source": "official_site",
        "contact_confidence": .99, "company_score": 95, "provider_ready": True,
        "commercial_offer_review_approved": True,  # never trusted
    }


def proof(message=None):
    message = message or record()
    return {
        "source": "empiredb_sales_director_review_v1",
        "intent_id": ID, "copy_current": True, "verdict": "approved",
        "reviewer_role": "empire_sales_director_reviewer",
        "copy_digest": sales_director_copy_digest(
            intent_id=ID, recipient=message["recipient"],
            subject=message["subject"], body=message["body_text"]),
        "reviewed_at": (NOW - timedelta(minutes=4)).isoformat(),
        "expires_at": (NOW + timedelta(minutes=30)).isoformat(),
    }


def verdict(review=None, director_proof=None, **overrides):
    review = review or record()
    director_proof = director_proof if director_proof is not None else proof()
    return evaluate_outbound(
        review, {**context(), **overrides}, sales_director_proof=director_proof,
        policy=OutboundGovernorPolicy(mode="GUARDED_EXECUTE", allow_auto_send=True),
        now=NOW,
    )


def test_exact_director_proof_cannot_waive_first_touch_message_requirements():
    # An otherwise signed message is still a premature cold sales pitch.
    result = verdict()
    assert result["decision"] == "ESCALATE"
    assert result["mutation_authorized"] is False
    assert any(
        "commercial_offer_in_initial_contact" in x
        for x in result["checks"]["evidence_holds"]
    )


def test_valid_director_review_does_not_automatically_approve_pending_intent():
    pending = record()
    pending.update(status="pending_approval", approved_by=None, approved_at=None)
    result = evaluate_outbound(
        pending, context(), sales_director_proof=proof(),
        policy=OutboundGovernorPolicy(mode="GUARDED_EXECUTE", allow_auto_approval=True),
        now=NOW,
    )
    # The cold copy is not relationship-first and has no canonical provenance.
    # Even requesting auto-approval cannot progress it.
    assert result["decision"] == "ESCALATE"
    assert result["mutation_authorized"] is False


@pytest.mark.parametrize("change", [
    {"recipient": "another@example.com"}, {"subject": "Changed offer"},
    {"body_text": "Changed content. " + POSTAL_ADDRESS},
    {"intent_id": "22222222-2222-4222-8222-222222222222"},
    {"approved_at": (NOW - timedelta(minutes=6)).isoformat()},
    {"approved_by": ""},
])
def test_changed_copy_identity_or_founder_attestation_rejects(change):
    r = {**record(), **change}
    v = verdict(review=r)
    assert v["decision"] == "ESCALATE"
    assert v["mutation_authorized"] is False


@pytest.mark.parametrize("change", [
    {"source": "candidate_metadata"}, {"verdict": "rejected"},
    {"copy_current": False}, {"reviewer_role": "founder"},
    {"copy_digest": "0" * 64},
    {"reviewed_at": (NOW + timedelta(minutes=1)).isoformat()},
    {"expires_at": (NOW - timedelta(minutes=1)).isoformat()},
    {"intent_id": "22222222-2222-4222-8222-222222222222"},
])
def test_stale_wrong_owner_or_fabricated_proof_rejects(change):
    p = {**proof(), **change}
    v = verdict(director_proof=p)
    assert v["decision"] == "ESCALATE"
    assert v["mutation_authorized"] is False


def test_context_flags_do_not_create_director_authority():
    context_data = context()
    context_data["sales_director_proof"] = proof()
    assert evaluate_outbound(
        record(), context_data, policy=OutboundGovernorPolicy(
            mode="GUARDED_EXECUTE", allow_auto_send=True), now=NOW
    )["decision"] == "ESCALATE"


def test_suppression_remains_hard_hold_even_with_valid_director():
    assert verdict(suppressed=True)["decision"] == "HOLD"


def test_nonmatching_text_is_never_accepted_as_evidence():
    p = deepcopy(proof())
    p["copy_digest"] = "copy-sha256:" + p["copy_digest"]
    assert not director_review_verified(record(), p, now=NOW)


def test_digest_is_unicode_sensitive_and_copy_exact():
    a = sales_director_copy_digest(intent_id=ID, recipient="A@example.com",
                                   subject="Test", body="café")
    b = sales_director_copy_digest(intent_id=ID, recipient="a@example.com",
                                   subject="Test", body="cafe")
    assert a != b
