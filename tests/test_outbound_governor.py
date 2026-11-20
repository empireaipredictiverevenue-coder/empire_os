from datetime import datetime, timedelta, timezone

import pytest

from empire_os.outbound_governor import OutboundGovernorPolicy, evaluate_outbound


def review(**overrides):
    value = {
        "decision": "review",
        "intent_id": "00000000-0000-0000-0000-000000000001",
        "channel": "email",
        "recipient": "buyer@example.com",
        "subject": "Quick question",
        "body_text": (
            "Hello. Worth me sending the outline?\n\n"
            "If you'd rather not hear from me, reply opt out.\n\n"
            "Empire-AI Intelligent Systems\n"
            "68 Wentbridge Road\nBolton\nBL1 2QR\nUK"
        ),
        "status": "pending_approval",
        "expires_at": (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat(),
        "actual_revenue": False,
    }
    value.update(overrides)
    return value


def context(**overrides):
    value = {
        "suppressed": False,
        "review_ready": True,
        "outreach_ready": True,
        "bound_to_decision_maker": True,
        "contact_source": "official_site",
        "contact_confidence": 0.75,
        "company_score": 85,
        "provider_ready": True,
        "commercial_offer_review_approved": True,
    }
    value.update(overrides)
    return value


def test_observe_escalates_without_authenticated_sales_director_proof():
    result = evaluate_outbound(review(), context())
    assert result["decision"] == "ESCALATE"
    assert result["mutation_authorized"] is False
    assert "commercial_offer_review_unverified" in result["checks"]["evidence_holds"]


def test_guarded_execute_cannot_auto_approve_with_spoofed_review_flag():
    result = evaluate_outbound(
        review(), context(commercial_offer_review_approved=True),
        policy=OutboundGovernorPolicy(
            mode="GUARDED_EXECUTE", allow_auto_approval=True
        ),
    )
    assert result["decision"] == "ESCALATE"
    assert result["mutation_authorized"] is False
    assert "commercial_offer_review_unverified" in result["checks"]["evidence_holds"]


def test_preapproved_intent_cannot_auto_send_with_spoofed_review_flag():
    result = evaluate_outbound(
        review(status="approved"), context(commercial_offer_review_approved=True),
        policy=OutboundGovernorPolicy(
            mode="GUARDED_EXECUTE",
            allow_auto_approval=False,
            allow_auto_send=True,
        ),
    )
    assert result["decision"] == "ESCALATE"
    assert result["mutation_authorized"] is False
    assert "commercial_offer_review_unverified" in result["checks"]["evidence_holds"]


def test_missing_evidence_escalates_instead_of_auto_approving():
    result = evaluate_outbound(
        review(), context(contact_confidence=0.4),
        policy=OutboundGovernorPolicy(
            mode="GUARDED_EXECUTE", allow_auto_approval=True
        ),
    )
    assert result["decision"] == "ESCALATE"
    assert "contact_confidence_below_policy" in result["checks"]["evidence_holds"]


def test_suppression_is_hard_hold():
    result = evaluate_outbound(review(), context(suppressed=True))
    assert result["decision"] == "HOLD"
    assert "recipient_suppressed" in result["checks"]["hard_holds"]


def test_missing_optout_cannot_trigger_automatic_mutation_without_director_proof():
    bad = review(body_text="Hello\n68 Wentbridge Road\nBolton\nBL1 2QR\nUK")
    result = evaluate_outbound(
        bad, context(commercial_offer_review_approved=True),
        policy=OutboundGovernorPolicy(mode="ASSIST"),
    )
    assert result["decision"] == "ESCALATE"
    assert result["mutation_authorized"] is False
    assert "missing_visible_opt_out" in result["checks"]["repairable"]
    assert "commercial_offer_review_unverified" in result["checks"]["evidence_holds"]


def test_auto_flags_are_rejected_outside_guarded_execute():
    with pytest.raises(ValueError, match="GUARDED_EXECUTE"):
        OutboundGovernorPolicy(mode="OBSERVE", allow_auto_approval=True)
    with pytest.raises(ValueError, match="GUARDED_EXECUTE"):
        OutboundGovernorPolicy(mode="OBSERVE", allow_auto_send=True)

@pytest.mark.parametrize('mode', ['OBSERVE', 'ASSIST', 'GUARDED_EXECUTE'])
def test_founder_excluded_domain_hard_blocks_even_approved_intent(mode):
    result = evaluate_outbound(
        review(recipient='partners@callvox.pro', status='approved'),
        context(suppressed=False),
        policy=OutboundGovernorPolicy(mode=mode, allow_auto_send=(mode=='GUARDED_EXECUTE')),
    )
    assert result['decision'] == 'HOLD'
    assert not result['mutation_authorized']
    assert 'founder_do_not_pursue_recipient_domain' in result['checks']['hard_holds']


def test_commercial_offer_review_missing_blocks_send_even_if_approved():
    result = evaluate_outbound(
        review(status="approved"), context(commercial_offer_review_approved=None),
        policy=OutboundGovernorPolicy(mode="GUARDED_EXECUTE", allow_auto_send=True),
    )
    assert result["decision"] == "ESCALATE"
    assert result["mutation_authorized"] is False
    assert "commercial_offer_review_unverified" in result["checks"]["evidence_holds"]
