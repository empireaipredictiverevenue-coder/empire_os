"""Founder relationship-first cold-note gate; synthetic fixture, no mail or CRM."""
import copy
from empire_os.outbound_department import plan_outbound_account, review_outbound_draft
from empire_os.business_contact_identity import POSTAL_ADDRESS

COMPANY = "Intercept Roofing & Construction"
REF = "official:intercept-roofing:site-page"
OBS = "Intercept Roofing & Construction publishes a dedicated commercial roofing service page"


def case():
    prospect = {
        "company_name": COMPANY,
        "company_name_verified": True,
        "decision_maker": "Trace Finch",
        "decision_title": "Owner",
        "contact_email": "trace@interceptroofing.com",
        "contact_route": "person_bound",
        "person_bound": True,
        "buyer_review_status": "pending",
        "relationship_first_research": {
            "company_name": COMPANY,
            "recipient_department_or_role": "Owner",
            "recipient_identity_researched": True,
            "decision_maker_or_department_verified": True,
            "first_party_source_reviewed": True,
            "first_party_source_url": "https://www.interceptroofing.com/commercial",
            "specific_observation": OBS,
            "why_relevant_to_recipient": "Owner of the roofing business",
        },
        "relationship_first_history": {
            "crm_and_mail_history_checked": True,
            "prior_contact_exists": False,
            "suppression_checked": True,
            "suppressed": False,
            "opt_out_checked": True,
            "opted_out": False,
        },
        "relationship_first_sender": {
            "verified_identity": True,
            "verified_business_details": True,
            "from_address": "phil@empire-ai.co.uk",
        },
    }
    ev = {
        "evidence_ref": REF,
        "summary": OBS,
        "verified": True,
        "fresh": True,
        "account_bound": True,
    }
    plan = plan_outbound_account(prospect, evidence=[ev])
    body = (
        "Hi Trace,\n\n"
        "I was looking at your published services. "
        + OBS
        + ". Your distinction between planned maintenance and reactive work "
        "is useful context for anyone researching commercial roofing, because "
        "those two types of enquiry need very different handling.\n\n"
        "The publicly described work is relevant to facilities teams trying "
        "to understand the services available in their area.\n"
        "How does your team currently distinguish the urgent enquiries from "
        "longer-term maintenance discussions?\n\n"
        f"Source reference: {REF}\n\n"
        f"Best,\nPhil\nFounder, Empire AI\n{POSTAL_ADDRESS}\n"
        'If you’d rather not hear from me, reply “opt out”.'
    )
    return prospect, plan, body


def check(prospect, plan, body):
    return review_outbound_draft(
        account=prospect, plan=plan,
        subject="A question on commercial roofing",
        body=body, used_evidence_refs=[REF],
    )


def test_original_owner_first_touch_reviewer_accepts_only_copy_review_not_send():
    prospect, plan, body = case()
    review = check(prospect, plan, body)
    assert review["relationship_first_review"]["content_review_eligible"] is True, review["blockers"]
    assert review["eligible"] is True, review["blockers"]
    assert review["execution_authority"] == "none"
    assert review["send_enabled"] is False
    assert review["relationship_first_review"]["source_claim_verified_independently"] is False
    assert review["relationship_first_review"]["send_authority"] == "none"


def test_missing_canonical_suppression_and_history_hold_cold_email():
    prospect, plan, body = case()
    prospect["relationship_first_history"] = {}
    report = check(prospect, plan, body)
    assert report["eligible"] is False
    assert "CRM_AND_MAIL_HISTORY_UNVERIFIED" in report["blockers"]
    assert "SUPPRESSION_CLEARANCE_UNVERIFIED" in report["blockers"]
    assert report["send_enabled"] is False


def test_fake_research_or_mismatched_company_holds():
    prospect, plan, body = case()
    prospect["relationship_first_research"]["company_name"] = "Unrelated Ltd"
    review = check(prospect, plan, body)
    assert review["eligible"] is False
    assert "COLD_RESEARCH_ACCOUNT_MISMATCH" in review["blockers"]


def test_commercial_question_is_not_whitelisted_by_one_question_exception():
    prospect, plan, body = case()
    body = body.replace(
        "How does your team currently distinguish the urgent enquiries from longer-term maintenance discussions?",
        "Would you be interested in our $499 paid pilot?",
    )
    review = check(prospect, plan, body)
    assert review["eligible"] is False
    assert "PREMATURE_CTA" in review["blockers"] or "PREMATURE_PRICE" in review["blockers"]


def test_question_exception_cannot_skip_strict_first_touch_check_for_other_actions():
    prospect, plan, body = case()
    for action_type in (
        "DRAFT_VALUE_TOUCH", "DRAFT_NURTURE_TOUCH", "HANDOFF_TO_CLOSER"
    ):
        alternate = dict(plan, action_type=action_type)
        result = check(prospect, alternate, body)
        assert result["eligible"] is False
        assert "PREMATURE_CTA" in result["blockers"]
        assert result["send_enabled"] is False
        assert result["execution_authority"] == "none"


def test_separate_post_reply_stage_does_not_apply_cold_gate_to_support_or_reply():
    prospect, plan, body = case()
    plan = dict(plan)
    plan["relationship_stage"] = "CONVERSATION"
    plan["touch_number"] = 2
    plan["action_type"] = "HANDOFF_TO_CLOSER"
    review = check(prospect, plan, body)
    assert review["relationship_first_review"] is None
    assert review["send_enabled"] is False
