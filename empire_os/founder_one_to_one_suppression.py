"""Exact-recipient and domain suppression for a governed first-touch email.

Canonical governor context currently checks exact-address suppressions. This
bounded query supplements it with the whole-domain and @domain records and
existing canonical first-touch history. A failure is never send clearance.
"""
from __future__ import annotations

import re
from typing import Any, Callable

EMAIL = re.compile(r"^[^@\s]{1,64}@[a-zA-Z0-9][a-zA-Z0-9.-]{1,251}\.[a-zA-Z]{2,24}$")
SUPPRESSION_SQL = """
SELECT count(*) FROM public.outbound_suppressions
WHERE lower(btrim(normalized_contact)) IN (%s, %s, %s)
"""
HISTORY_SQL = """
SELECT count(*) FROM public.outbound_intents
WHERE channel = 'email' AND lower(btrim(normalized_recipient)) = %s
AND id <> %s::uuid
AND status IN ('pending_approval','approved','sending','sent','delivered','replied','failed','suppressed')
"""


class OneToOnePreflightUnavailable(RuntimeError):
    """Never include DB credentials or private provider errors in responses."""


def read_one_to_one_preflight(
    dsn: str, *, recipient: str, intent_id: str,
    connect_factory: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    address = str(recipient or "").strip().casefold()
    if (not EMAIL.fullmatch(address)
            or not re.fullmatch(r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}", str(intent_id or ""))
            or not isinstance(dsn, str) or not dsn.strip()):
        raise OneToOnePreflightUnavailable("BOUND_CANONICAL_RECIPIENT_READER_REQUIRED")
    domain = address.rsplit('@', 1)[-1]
    if connect_factory is None:
        try:
            import psycopg
        except ImportError:
            raise OneToOnePreflightUnavailable("CANONICAL_READER_DRIVER_MISSING") from None
        connect_factory = psycopg.connect
    try:
        with connect_factory(dsn, connect_timeout=5) as conn:
            with conn.cursor() as cur:
                cur.execute("SET TRANSACTION READ ONLY")
                cur.execute("SET LOCAL ROLE empire_outbound_sender")
                cur.execute("SET LOCAL statement_timeout = '3000ms'")
                cur.execute(SUPPRESSION_SQL, (address, domain, '@' + domain))
                suppressed = cur.fetchone()
                cur.execute(HISTORY_SQL, (address, intent_id))
                earlier = cur.fetchone()
                cur.execute("ROLLBACK")
    except Exception:
        raise OneToOnePreflightUnavailable("CANONICAL_ONE_TO_ONE_PREFLIGHT_FAILED") from None
    if (not isinstance(suppressed, (tuple, list)) or len(suppressed) != 1
            or not isinstance(earlier, (tuple, list)) or len(earlier) != 1
            or type(suppressed[0]) is not int or type(earlier[0]) is not int
            or suppressed[0] < 0 or earlier[0] < 0):
        raise OneToOnePreflightUnavailable("INVALID_SUPPRESSION_OR_HISTORY_EVIDENCE")
    return {
        "schema_version": "empire.founder.one_to_one_preflight.v1",
        "source": "CANONICAL_EMPIREDB",
        "mode": "READ_ONLY",
        "exact_and_domain_suppression_cleared": suppressed[0] == 0,
        "no_existing_canonical_contact_history": earlier[0] == 0,
        "existing_suppression_match_count": suppressed[0],
        "existing_canonical_contact_count": earlier[0],
        "other_mailboxes_checked": False,
        "send_authorized": False,
        "database_writes": False,
    }



def bind_original_governor_contact_custody(
    sender_rpc: Any,
    review: dict[str, Any],
    context: dict[str, Any] | None,
    *,
    connect_factory: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """Add only independently observed HOLD facts from existing sender DB role.

    The exact-address + domain suppression and competing-intent history
    reader is *not* a review of all connected Gmail accounts or full Smart
    CRM provenance. A zero-hit result never creates a green light.
    A positive hit is a hard stop, even if the original candidate context
    says safe. Permission/read errors are an explicit fail-closed hold.
    """
    observed = dict(context or {})
    # The existing sender RPC must expose its actual DSN; never accept
    # a caller-provided DSN in message metadata or a draft's JSON.
    dsn = getattr(sender_rpc, "dsn", None)
    recipient = review.get("recipient") if isinstance(review, dict) else None
    intent_id = review.get("intent_id") if isinstance(review, dict) else None

    # Reuse the existing Buyer Network owner for POSITIVE already-contacted
    # and delivery/suppression holds, never for first-contact clearance.
    # The registry is a cross-client company history and may be stale; it is
    # deliberately not tenant authorisation and cannot approve new contacts.
    observed["original_buyer_network_history_checked"] = False
    observed["original_buyer_network_history_state"] = "SOURCE_UNAVAILABLE"
    try:
        from empire_os.buyer_network_contact_history_gate import (
            load_context as original_contact_context,
            review as original_contact_review,
        )
        if isinstance(recipient, str) and EMAIL.fullmatch(recipient.strip().casefold()):
            domain = recipient.strip().casefold().rsplit("@", 1)[-1]
            owner_context = original_contact_context()
            history = original_contact_review(domain, owner_context)
            state = history.get("state")
            if (history.get("outbound_authorized") is False
                    and isinstance(state, str)):
                observed["original_buyer_network_history_checked"] = (
                    owner_context.get("available") is True
                    and state != "SOURCE_UNAVAILABLE"
                )
                observed["original_buyer_network_history_state"] = state
                if state not in (
                    "UNKNOWN_HISTORY", "DISCOVERED_NO_CONFIRMED_CONTACT",
                    "SOURCE_UNAVAILABLE",
                ):
                    observed["prior_contact_outcome"] = (
                        "EXISTING_RELATIONSHIP_OR_HOLD_REQUIRES_REVIEW"
                    )
                if state == "DO_NOT_PURSUE":
                    observed["suppressed"] = True
    except (OSError, ValueError, TypeError, KeyError, RuntimeError):
        # A stale/malformed owner source is NEVER a missing-history clearance.
        observed["original_buyer_network_history_state"] = "SOURCE_UNAVAILABLE"

    # Do not allow an unbound object to self-attest a fresh relationship.
    observed["contact_history_checked"] = False
    observed["smart_crm_suppression_checked"] = False
    observed["original_db_contact_custody_verified"] = False
    observed["other_mailboxes_checked"] = False
    if observed.get("prior_contact_outcome") == "NO_PRIOR_CONTACT_VERIFIED":
        observed["prior_contact_outcome"] = "CROSS_MAILBOX_HISTORY_UNKNOWN"
    if not isinstance(dsn, str) or not dsn.strip():
        observed["original_db_contact_custody_status"] = "ORIGINAL_SENDER_DB_READER_UNAVAILABLE"
        return observed
    try:
        proof = read_one_to_one_preflight(
            dsn, recipient=str(recipient or ""), intent_id=str(intent_id or ""),
            connect_factory=connect_factory,
        )
    except OneToOnePreflightUnavailable:
        observed["original_db_contact_custody_status"] = "EXACT_RECIPIENT_DB_PROOF_UNAVAILABLE"
        return observed
    # Only this read-only DB reader may mark its own narrow evidence as checked.
    observed["original_db_contact_custody_verified"] = True
    observed["original_db_contact_custody_status"] = "EXACT_RECIPIENT_AND_DOMAIN_READ_ONLY"
    observed["original_db_exact_domain_suppression_clear"] = proof[
        "exact_and_domain_suppression_cleared"
    ]
    observed["original_db_prior_intent_clear"] = proof[
        "no_existing_canonical_contact_history"
    ]
    if proof["exact_and_domain_suppression_cleared"] is False:
        observed["suppressed"] = True
    if proof["no_existing_canonical_contact_history"] is False:
        observed["prior_contact_outcome"] = "ALREADY_CONTACTED"
    # Both positive facts apply to existing official tables only. Do NOT
    # set the mandatory global CRM/cross-mailbox freshness fields to True.
    return observed
