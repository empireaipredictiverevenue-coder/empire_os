"""Negative-only original Smart CRM/Outbound recipient history binding.

No external IO, real CRM tenant data, mail or mutable database operations.
"""
from types import SimpleNamespace
from datetime import datetime,timezone,timedelta
from unittest.mock import patch
import pytest

from empire_os.founder_one_to_one_suppression import (
    bind_original_governor_contact_custody,
    read_one_to_one_preflight, OneToOnePreflightUnavailable, HISTORY_SQL,
)
from empire_os.outbound_governor import evaluate_outbound

IID = "11111111-1111-4111-8111-111111111111"
REVIEW = {"intent_id": IID, "recipient": "one@example.org"}
GREEN_CLAIMS = {
    "suppressed": False,
    "contact_history_checked": True,
    "smart_crm_suppression_checked": True,
    "prior_contact_outcome": "NO_PRIOR_CONTACT_VERIFIED",
    "other_mailboxes_checked": True,
}


class Cursor:
    def __init__(self, suppression, history):
        self.rows = iter([(suppression,), (history,)])
        self.executed=[]
    def __enter__(self): return self
    def __exit__(self,*args): return False
    def execute(self,query,params=None): self.executed.append((query,params))
    def fetchone(self): return next(self.rows)


class Connection:
    def __init__(self, suppression, history):
        self.cursor_value = Cursor(suppression,history)
    def __enter__(self): return self
    def __exit__(self,*args): return False
    def cursor(self): return self.cursor_value


def bind(*, suppression=0, history=0, dsn="test-dsn", context=None, raise_io=False):
    conn=Connection(suppression,history)
    def cf(*args,**kwargs):
        if raise_io:raise RuntimeError("credential or role failure")
        return conn
    result=bind_original_governor_contact_custody(
        SimpleNamespace(dsn=dsn),REVIEW,
        GREEN_CLAIMS if context is None else context,
        connect_factory=cf,
    )
    return result,conn


def test_actual_db_negative_hit_never_mints_full_crm_or_mailbox_clearance():
    row,conn=bind()
    assert row["original_db_contact_custody_verified"] is True
    assert row["original_db_contact_custody_status"] == "EXACT_RECIPIENT_AND_DOMAIN_READ_ONLY"
    assert row["original_db_exact_domain_suppression_clear"] is True
    assert row["original_db_prior_intent_clear"] is True
    assert row["suppressed"] is False
    assert row["contact_history_checked"] is False
    assert row["smart_crm_suppression_checked"] is False
    assert row["other_mailboxes_checked"] is False
    assert row["prior_contact_outcome"] == "CROSS_MAILBOX_HISTORY_UNKNOWN"
    assert conn.cursor_value.executed[0][0] == "SET TRANSACTION READ ONLY"
    assert conn.cursor_value.executed[1][0] == "SET LOCAL ROLE empire_outbound_sender"
    assert conn.cursor_value.executed[-1][0] == "ROLLBACK"


def test_source_sql_blocks_other_pending_or_approved_intents_without_false_absence():
    for status in ("pending_approval","approved","sending",
                   "sent","delivered","replied","failed","suppressed"):
        assert f"'{status}'" in HISTORY_SQL
    assert "AND id <> %s::uuid" in HISTORY_SQL


def test_canonical_domain_suppression_is_a_hard_hold_even_with_green_claims():
    row,_=bind(suppression=1)
    assert row["suppressed"] is True
    assert row["original_db_exact_domain_suppression_clear"] is False
    assert row["contact_history_checked"] is False


def test_canonical_prior_intent_overrides_fake_no_previous_contact():
    row,_=bind(history=2)
    assert row["prior_contact_outcome"] == "ALREADY_CONTACTED"
    assert row["original_db_prior_intent_clear"] is False


def test_missing_sender_dsn_not_forgiven_by_agent_flags():
    row,_=bind(dsn="")
    assert row["original_db_contact_custody_verified"] is False
    assert row["original_db_contact_custody_status"] == "ORIGINAL_SENDER_DB_READER_UNAVAILABLE"
    assert row["other_mailboxes_checked"] is False
    assert row["contact_history_checked"] is False


def test_database_read_error_is_a_hold_without_leaking_secret():
    row,_=bind(raise_io=True)
    assert row["original_db_contact_custody_verified"] is False
    assert row["original_db_contact_custody_status"] == "EXACT_RECIPIENT_DB_PROOF_UNAVAILABLE"
    assert row["smart_crm_suppression_checked"] is False


def test_original_sender_actual_privileged_context_cannot_be_self_reported():
    row,_=bind(context={**GREEN_CLAIMS, "suppressed":True})
    assert row["suppressed"] is True
    row,_=bind(context={**GREEN_CLAIMS, "prior_contact_outcome":"ALREADY_CONTACTED"})
    assert row["prior_contact_outcome"] == "ALREADY_CONTACTED"


def test_original_real_governor_never_accepts_bounded_db_negative_as_full_history():
    from tests.test_relationship_first_runtime_integration_20261119 import (
        payload,context,director_proof,NOW,
    )
    review=payload()
    row,_=bind(context=context())
    row["provider_ready"]=True
    with (
        patch("empire_os.outbound_governor.is_do_not_pursue_domain",return_value=False),
        patch("empire_os.outbound_governor.commercial_outbound_hold",return_value={"blocked":False}),
    ):
        result=evaluate_outbound(review,row,sales_director_proof=director_proof(review),
                                 now=NOW)
    assert result["decision"]=="ESCALATE"
    assert result["mutation_authorized"] is False
    assert "ORIGINAL_RELATIONSHIP_HISTORY_UNCHECKED" in result["checks"]["evidence_holds"]
    assert "CANONICAL_SMART_CRM_SUPPRESSION_UNVERIFIED" in result["checks"]["evidence_holds"]


@pytest.mark.parametrize("prior_state", [
    "PERSONAL_GMAIL_SENT_ALREADY_CONTACTED",
    "WORKSPACE_SENT_ALREADY_CONTACTED",
    "FOUNDER_FORM_SUBMITTED",
    "EXISTING_CONVERSATION",
    "DELIVERY_HOLD",
    "WORKSPACE_RECIPROCAL_THREAD_OBSERVED",
])
def test_original_buyer_history_positive_signal_cannot_be_downgraded_to_first_touch(prior_state):
    from empire_os import buyer_network_contact_history_gate as original
    with (
        patch.object(original, "load_context", return_value={"available": True}),
        patch.object(original, "review", return_value={
            "state": prior_state, "outbound_authorized": False,
            "gmail_snapshot_fresh": False,
        }),
    ):
        row, _ = bind()
    assert row["original_buyer_network_history_checked"] is True
    assert row["original_buyer_network_history_state"] == prior_state
    assert row["prior_contact_outcome"] == "EXISTING_RELATIONSHIP_OR_HOLD_REQUIRES_REVIEW"
    assert row["smart_crm_suppression_checked"] is False
    assert row["contact_history_checked"] is False
    assert row["other_mailboxes_checked"] is False


def test_original_do_not_pursue_is_hard_hold_independent_of_db_no_hit():
    from empire_os import buyer_network_contact_history_gate as original
    with (
        patch.object(original, "load_context", return_value={"available": True}),
        patch.object(original, "review", return_value={
            "state": "DO_NOT_PURSUE", "outbound_authorized": False,
        }),
    ):
        row, _ = bind()
    assert row["suppressed"] is True
    assert row["prior_contact_outcome"] == "EXISTING_RELATIONSHIP_OR_HOLD_REQUIRES_REVIEW"


@pytest.mark.parametrize("state", [
    "UNKNOWN_HISTORY", "DISCOVERED_NO_CONFIRMED_CONTACT", "SOURCE_UNAVAILABLE",
])
def test_non_positive_original_buyer_history_never_creates_first_touch_authority(state):
    from empire_os import buyer_network_contact_history_gate as original
    with (
        patch.object(original, "load_context", return_value={"available": False}),
        patch.object(original, "review", return_value={
            "state": state, "outbound_authorized": False,
        }),
    ):
        row, _ = bind()
    assert row["prior_contact_outcome"] == "CROSS_MAILBOX_HISTORY_UNKNOWN"
    assert row["original_buyer_network_history_state"] == state
    assert row["contact_history_checked"] is False
    assert row["smart_crm_suppression_checked"] is False


def test_real_original_production_buyer_history_marks_personal_sent_before_any_db_clear():
    # Explicit local production-source observation: no live Gmail connection
    # or database query, and no customer data is printed or written.
    from empire_os.buyer_network_contact_history_gate import load_context, review
    state=review("dfwturf.com",load_context())
    assert state["state"] == "PERSONAL_GMAIL_SENT_ALREADY_CONTACTED"
    assert state["outbound_authorized"] is False
    assert state["gmail_snapshot_fresh"] is False


def test_unavailable_original_buyer_history_fails_closed_without_external_details():
    from empire_os import buyer_network_contact_history_gate as original
    with patch.object(original,"load_context",side_effect=ValueError("PRIVATE_SECRET")):
        row, _ = bind()
    assert row["original_buyer_network_history_state"] == "SOURCE_UNAVAILABLE"
    assert "PRIVATE_SECRET" not in str(row)
    assert row["contact_history_checked"] is False


def test_executor_cannot_claim_message_when_original_personal_gmail_history_says_contacted():
    # Full original pipeline with a fake DB and transport, but the real
    # production Buyer Network owner marking an already-contacted domain.
    # No external send or live DB access.
    from tests.test_outbound_relationship_first_preclaim_executor_20261119 import (
        FakeRpc, FakeTransport, call, record,
    )
    from empire_os.outbound_governor_executor import OutboundGovernorExecutionError
    from empire_os import buyer_network_contact_history_gate as original
    r=record()
    r["recipient"]="info@dfwturf.com"
    rpc=FakeRpc(original=r)
    transport=FakeTransport()
    with (
        patch.object(original,"load_context",return_value={"available":True}),
        patch.object(original,"review",return_value={
            "state":"PERSONAL_GMAIL_SENT_ALREADY_CONTACTED",
            "outbound_authorized":False,"gmail_snapshot_fresh":False,
        }),
        pytest.raises(OutboundGovernorExecutionError,match="send gates held"),
    ):
        call(rpc,transport)
    assert "claim_outbound_send" not in rpc.calls
    assert not transport.calls
