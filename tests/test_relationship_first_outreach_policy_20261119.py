"""Mandatory first-contact gate: real negative controls, no sending or external I/O."""
from __future__ import annotations

from datetime import datetime, timezone, timedelta
import pytest
from empire_os.relationship_first_outreach_policy import (
    review_relationship_first_copy,
    review_outbound_first_contact_context,
)

NOW = datetime(2026, 11, 19, 16, 30, tzinfo=timezone.utc)
REF = "https://example.org/research/verified-source"
BODY = (
    "Hi Morgan,\n\n"
    "I noticed your team published a detailed update on battery material testing. "
    "The public methods section separates laboratory energy retention from "
    "longer-life conditions, which is an important distinction for anyone "
    "comparing manufacturing readiness.\n\n"
    "One practical detail stood out: the published study describes a specific "
    "cell format and operating condition rather than making claims about "
    "full-scale deployment. Source reference: " + REF + ".\n\n"
    "How does your team distinguish cell-level evidence from results that "
    "transfer reliably into production?\n\n"
    "Best,\nPhil\nFounder, Empire AI\n\n"
    "If you’d rather not hear from me, reply “opt out”."
)


def review(body=BODY, subject="A published battery testing distinction", ref=REF):
    return review_relationship_first_copy(subject=subject, body=body, evidence_ref=ref)


def test_proper_observation_and_one_noncommercial_question_pass_copy_only():
    got = review()
    assert got["copy_quality_passed"] is True
    assert got["send_authority"] == "none"
    assert got["external_source_truth_verified"] is False
    assert got["prior_contact_checked"] is False
    assert got["status"] == "COPY_REVIEW_PASS_SEND_STILL_GATED"


@pytest.mark.parametrize("intrusion", [
    "I hope this email finds you well.",
    "I wanted to reach out.",
    "We've developed an AI-powered platform.",
    "Would you be interested in our solution?",
    "We're testing a new product.",
])
def test_generic_openings_are_held(intrusion):
    got = review(BODY.replace("I noticed your team", intrusion + " I noticed your team"))
    assert "GENERIC_AI_SALES_OPENING" in got["blockers"] or "COMMERCIAL_OFFER_IN_INITIAL_CONTACT" in got["blockers"]


@pytest.mark.parametrize("intrusion", [
    "We offer our software.", "Book a demo this week.",
    "Our platform is ready.", "Can we schedule a call?",
    "Your budget is available; we have a paid pilot.",
])
def test_early_sales_are_held(intrusion):
    got = review(BODY.replace("One practical detail stood out", intrusion + " One practical detail stood out"))
    assert got["copy_quality_passed"] is False


def test_two_questions_and_purchase_question_are_held():
    assert "MULTIPLE_FIRST_CONTACT_QUESTIONS" in review(
        BODY.replace("How does your team", "What changed? How does your team")
    )["blockers"]
    assert "FIRST_CONTACT_COMMERCIAL_QUESTION" in review(
        BODY.replace("How does your team distinguish cell-level evidence from results that transfer reliably into production?",
                     "Would you pay for our technology review?")
    )["blockers"]


@pytest.mark.parametrize("bad", [
    BODY.replace("\n\n", "\n"),
    BODY.replace(REF, "an unnamed source"),
    BODY.replace("I noticed your team", "You’re losing sales; I noticed your team"),
    "Hi Morgan,\n\nQuick question?\n\nBest,\nPhil\nIf you’d rather not hear from me, reply “opt out”.",
])
def test_unsubstantiated_short_unformatted_and_unsourced_copy_is_held(bad):
    assert review(bad)["copy_quality_passed"] is False


@pytest.mark.parametrize("site",[
    "empire-ai.co.uk",
    "https://empire-ai.co.uk",
    "www.empire-ai.co.uk",
    "https://www.empire-ai.co.uk/buy",
    "https://mail.empire-ai.co.uk/",
    "http://empire-ai.co.uk",
])
def test_company_website_is_blocked_in_every_cold_first_contact(site):
    got=review(BODY.replace("Founder, Empire AI", "Founder, Empire AI"+chr(10)+site))
    assert got["copy_quality_passed"] is False
    assert "OWNED_WEBSITE_LINK_IN_FIRST_CONTACT" in got["blockers"]
    assert got["send_authority"]=="none"


def test_mail_sender_subdomain_is_not_a_website_link():
    from empire_os.relationship_first_outreach_policy import OWNED_WEBSITE
    assert OWNED_WEBSITE.search("phil@mail.empire-ai.co.uk") is None


def test_sender_address_is_not_a_website_link():
    got=review(BODY.replace("Founder, Empire AI", "Founder, Empire AI"+chr(10)+"phil@empire-ai.co.uk"))
    assert "OWNED_WEBSITE_LINK_IN_FIRST_CONTACT" not in got["blockers"]


def test_copy_review_accepts_non_template_opt_out_language():
    alternate = BODY.replace(
        "If you’d rather not hear from me, reply “opt out”.",
        "To opt out, reply STOP.",
    )
    assert review(alternate)["copy_quality_passed"] is True


def test_references_in_visible_source_line_after_signoff_are_accepted():
    alternate = BODY.replace(
        " Source reference: " + REF + ".",
        " The original article includes a detailed method section.",
    ) + "\nSource reference: " + REF
    assert review(alternate)["copy_quality_passed"] is True


def test_genuine_authentic_reply_and_transactional_flows_are_outside_cold_classifier():
    # The classifier itself provides no classification override: existing
    # authenticated reply and transactional owners are separate.
    got = review()
    assert got["send_authority"] == "none"
    assert "message_kind" not in got


def valid_context(**changes):
    result = {
        "first_party_relevance_verified": True,
        "contact_history_checked": True,
        "prior_contact_outcome": "NO_PRIOR_CONTACT_VERIFIED",
        "smart_crm_suppression_checked": True,
        "sender_identity_verified": True,
        "first_party_evidence_ref": REF,
        "contact_history_checked_at": NOW.isoformat(),
    }
    return {**result, **changes}


def test_original_trusted_context_flags_require_specific_fresh_proof():
    assert review_outbound_first_contact_context(valid_context(), evidence_ref=REF, now=NOW) == []
    missing = review_outbound_first_contact_context({}, evidence_ref=REF, now=NOW)
    assert "ORIGINAL_RELATIONSHIP_HISTORY_UNCHECKED" in missing
    assert "CANONICAL_SMART_CRM_SUPPRESSION_UNVERIFIED" in missing


def test_prior_contact_never_promoted_by_good_copy():
    got = review_outbound_first_contact_context(
        valid_context(prior_contact_outcome="ALREADY_CONTACTED"),
        evidence_ref=REF, now=NOW,
    )
    assert "PRIOR_CONTACT_OR_DUPLICATE_STATUS_REQUIRES_REVIEW" in got


def test_spoofed_source_or_stale_history_is_held():
    got = review_outbound_first_contact_context(
        valid_context(first_party_evidence_ref="https://different.org/signal",
                      contact_history_checked_at=(NOW - timedelta(days=3)).isoformat()),
        evidence_ref=REF, now=NOW,
    )
    assert "FIRST_PARTY_SOURCE_NOT_BOUND_TO_FINAL_COPY" in got
    assert "RELATIONSHIP_HISTORY_STALE_OR_UNDATED" in got
