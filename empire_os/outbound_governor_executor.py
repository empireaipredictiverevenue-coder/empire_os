"""Execution adapter for decisions emitted by the Phase 3E Outbound Governor."""
from __future__ import annotations

from typing import Any, Callable
import re


def _claimed_copy_fingerprint(claim: dict[str, Any]) -> str | None:
    """Read only the DB-authorised claim's copy ID; never caller draft metadata."""
    metadata = claim.get("metadata")
    value = metadata.get("copy_draft_id") if isinstance(metadata, dict) else None
    if value is None:
        return None
    if not isinstance(value, str) or re.fullmatch(r"copy-sha256:[0-9a-f]{64}", value) is None:
        raise OutboundGovernorExecutionError("invalid canonical copy draft fingerprint")
    return value

from empire_os.outbound_email_transport import (
    OutboundEmailTransport,
    ResendEmailTransport,
    GovernedGmailEmailTransport,
)
from empire_os.outbound_provider import OutboundProviderError, build_resend_send


class OutboundGovernorExecutionError(RuntimeError):
    pass


def _verify_current_original_outbound_authority(sender_rpc, intent_id: str) -> None:
    """Re-read canonical intent, relationship context and exact Sales Director proof.

    A direct call to this executor must not turn a forged/stale policy result
    into a provider send. All three scoped RPC reads precede the DB send claim.
    Missing original CRM provenance stays held (not synthesized from copy).
    """
    from collections.abc import Mapping
    from empire_os.founder_one_to_one_suppression import bind_original_governor_contact_custody
    from empire_os.outbound_governor import (
        OutboundGovernorPolicy, evaluate_outbound,
    )

    params = {"p_intent_id": intent_id}
    try:
        review = sender_rpc("get_outbound_intent_review", params)
        context = sender_rpc("get_outbound_governor_context", params)
        proof = sender_rpc("get_outbound_sales_director_review", params)
    except Exception as exc:
        raise OutboundGovernorExecutionError(
            "canonical outbound preclaim evidence unavailable"
        ) from exc
    if (not isinstance(review, Mapping)
            or not isinstance(context, Mapping)
            or not isinstance(proof, Mapping)
            or str(review.get("intent_id") or "") != intent_id
            or str(review.get("status") or "") != "approved"):
        raise OutboundGovernorExecutionError(
            "canonical outbound preclaim identity or approval unavailable"
        )
    try:
        context = bind_original_governor_contact_custody(
            sender_rpc, dict(review), dict(context),
        )
        checked = evaluate_outbound(
            review, context,
            policy=OutboundGovernorPolicy(
                mode="GUARDED_EXECUTE",
                allow_auto_approval=False,
                allow_auto_send=True,
            ),
            sales_director_proof=proof,
        )
    except (ValueError, TypeError, KeyError, RuntimeError) as exc:
        raise OutboundGovernorExecutionError(
            "canonical outbound preclaim policy evaluation failed"
        ) from exc
    if (checked.get("decision") != "AUTO_SEND_ELIGIBLE"
            or checked.get("mutation_authorized") is not True
            or checked.get("checks", {}).get(
                "relationship_first_copy_passed"
            ) is not True
            or any(checked.get("checks", {}).get(k) for k in (
                "hard_holds", "evidence_holds", "repairable"
            ))):
        raise OutboundGovernorExecutionError(
            "canonical relationship-first and original send gates held"
        )


def execute_governor_decision(
    decision: dict[str, Any],
    *,
    approver_rpc: Callable[[str, dict[str, Any]], Any] | None = None,
    sender_rpc: Callable[[str, dict[str, Any]], Any] | None = None,
    actor: str,
    sender: str | None = None,
    reply_to: str | None = None,
    resend_api_key: str | None = None,
    resend_module: Any | None = None,
    email_transport: OutboundEmailTransport | None = None,
) -> dict[str, Any]:
    """Execute one already-evaluated governor decision, fail-closed."""
    action = str(decision.get("decision") or "")
    intent_id = str(decision.get("intent_id") or "")
    mode = str(decision.get("mode") or "")
    if mode != "GUARDED_EXECUTE":
        raise OutboundGovernorExecutionError("GUARDED_EXECUTE decision required")
    if decision.get("mutation_authorized") is not True:
        raise OutboundGovernorExecutionError("mutation authorization required")
    if not intent_id or not actor:
        raise OutboundGovernorExecutionError("intent id and actor required")


    if action == "AUTO_APPROVE_ELIGIBLE":
        # A caller could forge a policy result. Automatic approval must never
        # mint founder authority at the executor boundary.
        raise OutboundGovernorExecutionError(
            "automatic outbound founder approval disabled"
        )

    if action == "AUTO_SEND_ELIGIBLE":
        if sender_rpc is None:
            raise OutboundGovernorExecutionError("sender transport required")
        if not sender or not reply_to:
            raise OutboundGovernorExecutionError("sender provider configuration required")

        transport = email_transport
        if transport is None:
            if not resend_api_key:
                raise OutboundGovernorExecutionError(
                    "sender provider configuration required"
                )
            transport = ResendEmailTransport(
                api_key=resend_api_key,
                resend_module=resend_module,
            )

        provider = str(getattr(transport, "provider", "") or "").strip().lower()
        if not provider or not callable(getattr(transport, "send", None)):
            raise OutboundGovernorExecutionError("valid email transport required")

        # Independently re-read the existing owner immediately BEFORE the
        # single-flight database claim, even when a caller supplied an
        # apparently approved governor decision. No preclaim writes.
        _verify_current_original_outbound_authority(sender_rpc, intent_id)
        claim = sender_rpc("claim_outbound_send", {
            "p_intent_id": intent_id,
            "p_actor": actor,
        })
        payload = build_resend_send(claim, sender=sender, reply_to=reply_to)
        copy_draft_id = _claimed_copy_fingerprint(claim)
        receipt_metadata = {"provider": provider, "governor": True}
        if copy_draft_id is not None:
            receipt_metadata["copy_draft_id"] = copy_draft_id
        try:
            provider_message_id = (
                transport.send_claim(claim, sender=sender, reply_to=reply_to)
                if isinstance(transport, GovernedGmailEmailTransport)
                else transport.send(payload)
            )
        except OutboundProviderError as exc:
            try:
                sender_rpc("record_outbound_delivery", {
                    "p_intent_id": intent_id,
                    "p_event_type": "reconciliation_required",
                    "p_actor": actor,
                    "p_provider_message_id": "",
                    "p_payload": {
                        "provider": provider,
                        "governor": True,
                        "provider_outcome": "unknown",
                        "error_type": type(exc).__name__,
                    },
                })
            except Exception as record_exc:
                raise OutboundGovernorExecutionError(
                    "provider outcome unknown and reconciliation record failed"
                ) from record_exc
            raise OutboundGovernorExecutionError(
                "provider outcome unknown; reconciliation required"
            ) from exc

        result = sender_rpc("record_outbound_delivery", {
            "p_intent_id": intent_id,
            "p_event_type": "sent",
            "p_actor": actor,
            "p_provider_message_id": provider_message_id,
            "p_payload": receipt_metadata,
        })
        return {
            "decision": "AUTO_SENT",
            "intent_id": intent_id,
            "provider_message_id": provider_message_id,
            "result": result,
            "actual_revenue": False,
        }

    raise OutboundGovernorExecutionError(f"non-executable governor action: {action}")
