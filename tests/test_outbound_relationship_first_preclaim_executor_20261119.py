"""Original executor preclaim cold-outreach enforcement, isolated no-network tests."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import pytest

from empire_os.business_contact_identity import POSTAL_ADDRESS
from empire_os.commercial_sales_director_outbound_review import sales_director_copy_digest
from empire_os.outbound_governor_executor import (
    OutboundGovernorExecutionError, execute_governor_decision,
)

NOW = datetime.now(timezone.utc)
ID = "11111111-1111-4111-8111-111111111111"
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


def record(body=BODY):
    return {
        "intent_id": ID,
        "channel": "email",
        "recipient": "research@verified-example.org",
        "subject": "A published battery testing distinction",
        "body_text": body,
        "status": "approved",
        "approved_at": (NOW - timedelta(minutes=5)).isoformat(),
        "approved_by": "founder-authorized-in-fixture-only",
        "expires_at": (NOW + timedelta(hours=2)).isoformat(),
        "actual_revenue": False,
    }


def context(**overrides):
    doc = {
        "suppressed": False, "review_ready": True, "outreach_ready": True,
        "bound_to_decision_maker": True, "contact_source": "official_site",
        "contact_confidence": .95, "company_score": 92, "provider_ready": True,
        "first_party_relevance_verified": True, "contact_history_checked": True,
        "prior_contact_outcome": "NO_PRIOR_CONTACT_VERIFIED",
        "smart_crm_suppression_checked": True, "sender_identity_verified": True,
        "first_party_evidence_ref": REF,
        "contact_history_checked_at": NOW.isoformat(),
    }
    return {**doc, **overrides}


def director(review):
    return {
        "source": "empiredb_sales_director_review_v1",
        "verdict": "approved", "reviewer_role": "empire_sales_director_reviewer",
        "copy_current": True, "intent_id": review["intent_id"],
        "reviewed_at": (NOW - timedelta(minutes=10)).isoformat(),
        "expires_at": (NOW + timedelta(hours=1)).isoformat(),
        "copy_digest": sales_director_copy_digest(
            intent_id=ID, recipient=review["recipient"],
            subject=review["subject"], body=review["body_text"],
        ),
    }


class FakeRpc:
    def __init__(self, *, original=None, proof=None, crm=None, fail=None):
        self.original = original or record()
        self.proof = proof if proof is not None else director(self.original)
        self.crm = crm if crm is not None else context()
        self.fail = fail
        self.calls = []

    def __call__(self, function, params):
        self.calls.append(function)
        if self.fail == function:
            raise RuntimeError("unavailable trusted RPC")
        if function == "get_outbound_intent_review":
            return self.original
        if function == "get_outbound_governor_context":
            return self.crm
        if function == "get_outbound_sales_director_review":
            return self.proof
        if function == "claim_outbound_send":
            return {
                "decision": "authorized_send",
                "intent_id": ID, "channel": "email",
                "recipient": self.original["recipient"],
                "subject": self.original["subject"],
                "body_text": self.original["body_text"],
                "body_html": None, "actual_revenue": False,
            }
        if function == "record_outbound_delivery":
            return {"status": "recorded"}
        raise AssertionError(function)


class FakeTransport:
    provider = "mock"
    def __init__(self):
        self.calls = []
    def send(self, payload):
        self.calls.append(payload)
        return "fictional-provider-message-id"


def call(rpc, transport):
    with (
        patch("empire_os.outbound_governor.is_do_not_pursue_domain",return_value=False),
        patch("empire_os.outbound_governor.commercial_outbound_hold",return_value={"blocked": False}),
        patch("empire_os.outbound_provider.require_no_commercial_hold",return_value=None),
    ):
        return execute_governor_decision(
            {
                "decision": "AUTO_SEND_ELIGIBLE",
                "intent_id": ID,
                "mode": "GUARDED_EXECUTE",
                "mutation_authorized": True,
            },
            sender_rpc=rpc, actor="synthetic-test-only",
            sender="Phil - Founder - Empire AI <founder@empire-ai.co.uk>",
            reply_to="reply@mail.empire-ai.co.uk",
            email_transport=transport,
        )


@pytest.mark.parametrize("failed_read", [
    "get_outbound_intent_review", "get_outbound_governor_context",
    "get_outbound_sales_director_review",
])
def test_canonical_rpc_unavailable_holds_before_claim(failed_read):
    rpc, transport = FakeRpc(fail=failed_read), FakeTransport()
    with pytest.raises(OutboundGovernorExecutionError, match="preclaim evidence unavailable"):
        call(rpc, transport)
    assert "claim_outbound_send" not in rpc.calls
    assert not transport.calls


@pytest.mark.parametrize("changed", [
    {"crm": {"contact_history_checked": False}},
    {"crm": {"prior_contact_outcome": "ALREADY_CONTACTED"}},
    {"crm": {"smart_crm_suppression_checked": False}},
    {"crm": {"provider_ready": False}},
    {"crm": {"suppressed": True}},
    {"crm": {"first_party_relevance_verified": False}},
    {"crm": {"contact_history_checked_at": "2001-01-01T00:00:00+00:00"}},
])
def test_preclaim_defeats_forged_decision_when_original_context_not_clear(changed):
    rpc = FakeRpc(crm=context(**changed["crm"]))
    transport = FakeTransport()
    with pytest.raises(OutboundGovernorExecutionError, match="send gates held"):
        call(rpc, transport)
    assert "claim_outbound_send" not in rpc.calls
    assert not transport.calls


def test_exact_copy_changed_after_approval_holds_before_claim():
    different = record(body=BODY.replace(
        "How does your team distinguish cell-level evidence from results that transfer reliably into production?",
        "Book a meeting to buy our paid pilot this week?",
    ))
    rpc = FakeRpc(original=different, proof=director(record()))
    transport = FakeTransport()
    with pytest.raises(OutboundGovernorExecutionError, match="send gates held"):
        call(rpc, transport)
    assert "claim_outbound_send" not in rpc.calls
    assert not transport.calls


def test_mismatched_canonical_intent_cannot_claim():
    wrong=record()
    wrong["intent_id"]="22222222-2222-4222-8222-222222222222"
    rpc=FakeRpc(original=wrong)
    with pytest.raises(OutboundGovernorExecutionError, match="identity or approval"):
        call(rpc, FakeTransport())
    assert "claim_outbound_send" not in rpc.calls


def test_all_green_flags_cannot_replace_independently_bound_original_db():
    # Fake RPCs have no dedicated DSN. Their all-true flags cannot prove
    # real CRM/Gmail history and must stop before claiming a message.
    rpc, transport = FakeRpc(), FakeTransport()
    with pytest.raises(OutboundGovernorExecutionError, match="send gates held"):
        call(rpc, transport)
    assert "claim_outbound_send" not in rpc.calls
    assert not transport.calls


def test_isolated_fully_authenticated_transport_contract_with_fake_db_reader():
    # Unit isolation ONLY: the real binder is tested separately and cannot
    # itself produce a cross-mailbox clear. This is never live send proof.
    rpc, transport = FakeRpc(), FakeTransport()
    with patch(
        "empire_os.founder_one_to_one_suppression.bind_original_governor_contact_custody",
        lambda _rpc, _review, ctx: dict(ctx),
    ):
        done = call(rpc, transport)
    assert done["decision"] == "AUTO_SENT"
    assert rpc.calls == [
        "get_outbound_intent_review",
        "get_outbound_governor_context",
        "get_outbound_sales_director_review",
        "claim_outbound_send", "record_outbound_delivery",
    ]
    assert len(transport.calls)==1
    assert transport.calls[0]["to"] == ["research@verified-example.org"]
