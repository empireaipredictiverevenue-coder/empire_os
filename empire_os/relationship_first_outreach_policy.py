"""Mandatory first-contact COPY gate for existing EmpireOS rapport and outbound owners.

Pure, deterministic review of draft structure and copy. It does not verify
identity, first-party source truth, contact history, consent or send authority.
Those belong to existing Buyer Scout, Smart CRM, Sales Director and outbound
governor. Failure never mints approval; authentic replies/support use existing
separate channel owners and are not classified by this cold-intro evaluator.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Mapping
import re

POLICY = "empire.rapport.relationship_first_cold_intro.v1"
GENERIC = re.compile(
    r"(?:i hope (?:this|the) email finds you well|i wanted to reach out|"
    r"just (?:reaching|checking) (?:out|in)|"
    r"we(?:'|’)ve developed an ai.powered platform|"
    r"we(?:'|’)re testing a new product|"
    r"would you be interested in (?:our|my) solution|"
    r"i came across your (?:website|business) and (?:thought|wanted) to)",
    re.I,
)
PITCH = re.compile(
    r"(?:[$£€]\s?\d|\b(?:pricing|paid pilot|pilot programme|pilot program|"
    r"book (?:a|the) (?:call|demo|meeting)|schedule (?:a|the) (?:demo|call|meeting)|"
    r"calendar link|checkout|monthly fee|our (?:ai |data |new )?(?:platform|"
    r"service|product|solution|software)|we (?:sell|offer)|"
    r"our (?:lead generation|sales automation)|"
    r"do you have (?:a )?budget|would you (?:buy|pay|book)|"
    r"can we (?:book|schedule)|"
    r"guaranteed (?:revenue|leads|results))\b)",
    re.I,
)
CLAIMS = re.compile(
    r"\b(?:you(?:'|’)re losing|your (?:business|team) (?:is|are) struggling|"
    r"you need (?:our|my) solution|"
    r"we (?:guarantee|can guarantee) (?:results|revenue|sales)|"
    r"we(?:'|’)ve already helped you)\b",
    re.I,
)
SALES_QUESTION = re.compile(
    r"(?:budget|pric(?:e|ing)|buy|buying|pay|purchase|"
    r"paid|pilot|demo|book|calendar|meeting|schedule|"
    r"would you be interested|are you interested|"
    r"can we (?:call|chat)|"
    r"can i (?:send|show) (?:you )?(?:my|our))",
    re.I,
)
SIGNOFF = re.compile(r"(?im)^\s*(?:best|best regards|kind regards|regards|cheers|thanks),?\s*$")
FOOTER = re.compile(
    r"(?im)^\s*(?:if you[’']d (?:rather not hear from me|prefer no further emails)|"
    r"to opt[ -]?out[, :]|unsubscribe(?: by|:)|"
    r"if you (?:prefer not to receive|don[’']t want) further)"
)
WORDS = re.compile(r"\b[\w]+(?:[’'-][\w]+)*\b", re.UNICODE)
PARAGRAPH = re.compile(r"\n\s*\n")


OWNED_WEBSITE = re.compile(r"(?<![\w@.-])(?:https?://)?(?:[a-z0-9-]+\.)*empire-ai\.co\.uk(?:/[^\s]*)?", re.I)


def _content(body: str) -> str:
    before = FOOTER.split(body, maxsplit=1)[0].strip()
    before = SIGNOFF.split(before, maxsplit=1)[0].strip()
    return before


def review_relationship_first_copy(
    *, subject: str, body: str, evidence_ref: str | None,
) -> dict[str, Any]:
    """Hold unsupported copy. PASS is a copy review only, never permission to send."""
    blockers: list[str] = []
    advisories: list[str] = []
    if (type(subject) is not str or not 1 <= len(subject) <= 160
            or type(body) is not str or not 1 <= len(body) <= 5000):
        return {
            "policy": POLICY,
            "status": "HOLD_INVALID_COLD_COPY",
            "copy_quality_passed": False,
            "blockers": ["BOUNDED_SUBJECT_AND_BODY_REQUIRED"],
            "advisories": [],
            "send_authority": "none",
        }
    main = _content(body)
    if OWNED_WEBSITE.search(subject) or OWNED_WEBSITE.search(body):
        blockers.append("OWNED_WEBSITE_LINK_IN_FIRST_CONTACT")
    word_count = len(WORDS.findall(main))
    if not 70 <= word_count <= 120:
        advisories.append("PREFERRED_70_TO_120_WORDS_EXCLUDING_SIGNATURE")
    if word_count < 35:
        blockers.append("INSUFFICIENT_SUBSTANTIVE_VALUE")
    if word_count > 190:
        blockers.append("FIRST_CONTACT_NOT_CONCISE")
    if not PARAGRAPH.search(main):
        blockers.append("PARAGRAPH_SPACING_REQUIRED")
    if GENERIC.search(main) or GENERIC.search(subject):
        blockers.append("GENERIC_AI_SALES_OPENING")
    if PITCH.search(main) or PITCH.search(subject):
        blockers.append("COMMERCIAL_OFFER_IN_INITIAL_CONTACT")
    if CLAIMS.search(main):
        blockers.append("UNVERIFIED_RECIPIENT_PROBLEM_OR_OUTCOME")
    if main.count("?") > 1:
        blockers.append("MULTIPLE_FIRST_CONTACT_QUESTIONS")
    elif main.count("?") == 1:
        question_line = next((part for part in main.splitlines() if "?" in part), "")
        if SALES_QUESTION.search(question_line):
            blockers.append("FIRST_CONTACT_COMMERCIAL_QUESTION")
    # The original Workspace owner can place a source reference after the
    # professional sign-off. Keep that visible provenance valid without
    # treating an internal source claim as verified first-party research.
    if (not isinstance(evidence_ref, str) or not 8 <= len(evidence_ref) <= 400
            or evidence_ref not in body):
        blockers.append("SOURCE_BACKED_OBSERVATION_NOT_PRESENT_IN_MESSAGE")
    if FOOTER.search(body) is None:
        blockers.append("EASY_OPT_OUT_NOT_PRESENT")
    # This check is textual only; a plausible URL or declared company name
    # can never prove an independent source, personhood or consent.
    return {
        "policy": POLICY,
        "status": "COPY_REVIEW_PASS_SEND_STILL_GATED" if not blockers else "HOLD_RELATIONSHIP_FIRST_COPY",
        "copy_quality_passed": not blockers,
        "blockers": sorted(set(blockers)),
        "advisories": advisories,
        "word_count_excluding_signature": word_count,
        "external_source_truth_verified": False,
        "prior_contact_checked": False,
        "crm_suppression_cleared": False,
        "send_authority": "none",
    }


def review_outbound_first_contact_context(
    context: Mapping[str, Any] | None,
    *, evidence_ref: str | None,
    now: datetime,
) -> list[str]:
    """Extra hold on original governor. Context is read from original CRM RPC.

    Not a second contact database. Typed/self-declared sender flags are never
    sufficient without existing Director review and founder approval.
    """
    holds: list[str] = []
    if not isinstance(context, Mapping) or now.tzinfo is None:
        return ["RELATIONSHIP_CONTEXT_OR_CLOCK_UNVERIFIED"]
    if context.get("first_party_relevance_verified") is not True:
        holds.append("FIRST_PARTY_RECIPIENT_RELEVANCE_UNVERIFIED")
    if context.get("contact_history_checked") is not True:
        holds.append("ORIGINAL_RELATIONSHIP_HISTORY_UNCHECKED")
    # A prior contact isn't an instruction to start cold outreach again.
    if context.get("prior_contact_outcome") != "NO_PRIOR_CONTACT_VERIFIED":
        holds.append("PRIOR_CONTACT_OR_DUPLICATE_STATUS_REQUIRES_REVIEW")
    if context.get("smart_crm_suppression_checked") is not True:
        holds.append("CANONICAL_SMART_CRM_SUPPRESSION_UNVERIFIED")
    if context.get("sender_identity_verified") is not True:
        holds.append("APPROVED_WORKSPACE_SENDER_IDENTITY_UNVERIFIED")
    if (not isinstance(evidence_ref, str) or not evidence_ref.strip()
            or context.get("first_party_evidence_ref") != evidence_ref):
        holds.append("FIRST_PARTY_SOURCE_NOT_BOUND_TO_FINAL_COPY")
    stamp = context.get("contact_history_checked_at")
    try:
        if not isinstance(stamp, str):
            raise ValueError
        checked = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        if checked.utcoffset() is None:
            raise ValueError
        age = now.astimezone(timezone.utc) - checked.astimezone(timezone.utc)
        if not timedelta(0) <= age <= timedelta(hours=24):
            raise ValueError
    except (TypeError, ValueError, OverflowError):
        holds.append("RELATIONSHIP_HISTORY_STALE_OR_UNDATED")
    return sorted(set(holds))
