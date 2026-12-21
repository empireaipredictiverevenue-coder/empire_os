"""Evidence packet and trusted-review boundary for buyer legal-entity bindings.

Public registry observations, first-party websites and uploaded agreements are
untrusted inputs until an independently authorised reviewer attests to the
exact packet digest. This module never fetches customer documents, sends mail,
writes a database row or provisions reviewer credentials.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import re
from typing import Any, Callable, Mapping
from urllib.parse import urlsplit


class BuyerEntityEvidenceError(ValueError):
    """Buyer/entity evidence packet is malformed or fails closed."""


AttestationVerifier = Callable[[str, Mapping[str, Any]], Mapping[str, Any]]

_HEX_SHA256 = re.compile(r"^[a-f0-9]{64}$")
_COMPANY_NUMBER = re.compile(r"^[A-Z0-9]{8}$")
_ALLOWED_EVIDENCE_KINDS = frozenset({
    "executed_counterparty_agreement",
    "signatory_authority",
    "first_party_domain_control",
})


def _text(value: Any, field: str, *, maximum: int = 500) -> str:
    if not isinstance(value, str):
        raise BuyerEntityEvidenceError(field + "_required")
    result = " ".join(value.split())
    if not result or len(result) > maximum:
        raise BuyerEntityEvidenceError(field + "_invalid")
    return result


def _uuid_text(value: Any, field: str) -> str:
    from uuid import UUID
    try:
        return str(UUID(str(value or "").strip()))
    except (TypeError, ValueError, AttributeError) as exc:
        raise BuyerEntityEvidenceError(field + "_must_be_canonical_uuid") from exc


def _timestamp(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise BuyerEntityEvidenceError(field + "_timestamp_required")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError, OverflowError) as exc:
        raise BuyerEntityEvidenceError(field + "_timestamp_invalid") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise BuyerEntityEvidenceError(field + "_timestamp_must_be_timezone_aware")
    return parsed.astimezone(timezone.utc).isoformat()


def _https_url(value: Any, field: str) -> str:
    url = _text(value, field, maximum=2000)
    try:
        parts = urlsplit(url)
        if (
            parts.scheme != "https" or not parts.hostname
            or parts.username or parts.password
            or parts.port not in (None, 443)
        ):
            raise ValueError
    except ValueError as exc:
        raise BuyerEntityEvidenceError(field + "_must_be_https_source") from exc
    return url


def _digest(value: Any, field: str) -> str:
    result = _text(value, field, maximum=64).lower()
    if not _HEX_SHA256.fullmatch(result):
        raise BuyerEntityEvidenceError(field + "_must_be_sha256")
    return result


def _legal_name(value: Any) -> str:
    # Preserve legal suffixes; only normalise whitespace and case.
    return " ".join(_text(value, "registered_legal_name").casefold().split())


def _domain(value: Any) -> str:
    domain = _text(value, "company_domain", maximum=253).casefold().rstrip(".")
    if (
        "://" in domain or "/" in domain or "@" in domain
        or "." not in domain or any(ch.isspace() for ch in domain)
    ):
        raise BuyerEntityEvidenceError("company_domain_invalid")
    return domain.removeprefix("www.")


def _evidence_item(value: Any, expected_kind: str) -> dict[str, str]:
    if not isinstance(value, Mapping):
        raise BuyerEntityEvidenceError(expected_kind + "_evidence_required")
    kind = _text(value.get("evidence_kind"), "evidence_kind", maximum=80)
    if kind != expected_kind or kind not in _ALLOWED_EVIDENCE_KINDS:
        raise BuyerEntityEvidenceError(expected_kind + "_evidence_kind_mismatch")
    return {
        "evidence_kind": kind,
        "source_ref": _https_url(value.get("source_ref"), kind + "_source_ref"),
        "content_sha256": _digest(value.get("content_sha256"), kind + "_content_sha256"),
        "captured_at": _timestamp(value.get("captured_at"), kind + "_captured_at"),
        "review_note_ref": _text(value.get("review_note_ref"), kind + "_review_note_ref"),
    }


def build_buyer_entity_evidence_packet(
    *,
    tenant_id: str,
    buyer_id: str,
    entity_id: str,
    jurisdiction: str,
    registration_id: str,
    registry_observation: Mapping[str, Any],
    executed_agreement: Mapping[str, Any],
    signatory_authority: Mapping[str, Any],
    first_party_domain: Mapping[str, Any],
    canonical_entity_record: Mapping[str, Any],
    now: datetime | None = None,
) -> dict[str, Any]:
    """Build a deterministic review packet; never self-approve it."""
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None or current.utcoffset() is None:
        raise BuyerEntityEvidenceError("current_time_must_be_timezone_aware")
    current = current.astimezone(timezone.utc)
    tenant = _uuid_text(tenant_id, "tenant_id")
    buyer = _uuid_text(buyer_id, "buyer_id")
    entity = _uuid_text(entity_id, "entity_id")
    jurisdiction_code = _text(jurisdiction, "jurisdiction", maximum=12).upper()
    reg_id = _text(registration_id, "registration_id", maximum=64).upper()

    if not isinstance(registry_observation, Mapping):
        raise BuyerEntityEvidenceError("authoritative_registry_observation_required")
    registry = dict(registry_observation)
    if registry.get("authoritative_registry_observation") is not True:
        raise BuyerEntityEvidenceError("registry_source_not_authoritative")
    if registry.get("exact_identifier_match") is not True:
        raise BuyerEntityEvidenceError("registry_identifier_not_exact")
    if registry.get("status") != "REGISTRY_OBSERVED" or str(
        registry.get("company_status") or ""
    ).casefold() != "active":
        raise BuyerEntityEvidenceError("registry_company_not_active")
    if str(registry.get("jurisdiction") or "").upper() != jurisdiction_code:
        raise BuyerEntityEvidenceError("registry_jurisdiction_mismatch")
    if str(registry.get("company_number") or "").upper() != reg_id:
        raise BuyerEntityEvidenceError("registry_registration_id_mismatch")
    if jurisdiction_code == "GB" and not _COMPANY_NUMBER.fullmatch(reg_id):
        raise BuyerEntityEvidenceError("uk_company_number_format_invalid")
    if jurisdiction_code == "GB" and (
        registry.get("registry") != "companies_house"
        or registry.get("source_adapter") != "companies_house_exact_company_number"
    ):
        raise BuyerEntityEvidenceError("uk_registry_exact_number_adapter_required")
    registry_captured = _timestamp(registry.get("captured_at"), "registry_captured_at")
    registry_age = current - datetime.fromisoformat(registry_captured)
    if registry_age.total_seconds() < -300 or registry_age.total_seconds() > 30 * 86400:
        raise BuyerEntityEvidenceError("registry_observation_stale_or_future")
    registry_receipt = {
        "registry": _text(registry.get("registry"), "registry", maximum=80),
        "jurisdiction": jurisdiction_code,
        "registration_id": reg_id,
        "registered_legal_name": _text(
            registry.get("registered_legal_name"), "registered_legal_name"
        ),
        "company_status": _text(registry.get("company_status"), "company_status", maximum=80),
        "source_url": _https_url(registry.get("source_url"), "registry_source_url"),
        "captured_at": registry_captured,
        "payload_sha256": _digest(registry.get("payload_sha256"), "registry_payload_sha256"),
        "source_adapter": _text(registry.get("source_adapter"), "registry_source_adapter", maximum=120),
    }
    if not isinstance(canonical_entity_record, Mapping):
        raise BuyerEntityEvidenceError("canonical_entity_record_required")
    canonical_entity_id = _uuid_text(
        canonical_entity_record.get("entity_id"), "canonical_entity_id"
    )
    if canonical_entity_id != entity:
        raise BuyerEntityEvidenceError("canonical_entity_id_mismatch")
    if str(canonical_entity_record.get("registration_id") or "").upper() != reg_id:
        raise BuyerEntityEvidenceError("canonical_entity_registration_mismatch")
    if _legal_name(canonical_entity_record.get("registered_legal_name")) != _legal_name(
        registry.get("registered_legal_name")
    ):
        raise BuyerEntityEvidenceError("canonical_entity_legal_name_mismatch")
    canonical_source_ref = _text(
        canonical_entity_record.get("source_ref"), "canonical_entity_source_ref"
    )
    if canonical_source_ref != "empiredb:business_entities:" + entity:
        raise BuyerEntityEvidenceError("canonical_entity_source_ref_mismatch")
    canonical_captured = _timestamp(
        canonical_entity_record.get("captured_at"), "canonical_entity_captured_at"
    )
    canonical_age = current - datetime.fromisoformat(canonical_captured)
    if canonical_age.total_seconds() < -300 or canonical_age.total_seconds() > 30 * 86400:
        raise BuyerEntityEvidenceError("canonical_entity_record_stale_or_future")
    canonical_entity_receipt = {
        "entity_id": canonical_entity_id,
        "registration_id": reg_id,
        "registered_legal_name": registry_receipt["registered_legal_name"],
        "source_ref": canonical_source_ref,
        "content_sha256": _digest(
            canonical_entity_record.get("content_sha256"),
            "canonical_entity_content_sha256",
        ),
        "captured_at": canonical_captured,
    }
    agreement = _evidence_item(
        executed_agreement, "executed_counterparty_agreement"
    )
    authority = _evidence_item(signatory_authority, "signatory_authority")
    domain_evidence = _evidence_item(
        first_party_domain, "first_party_domain_control"
    )
    company_domain = _domain(first_party_domain.get("company_domain"))
    domain_host = (urlsplit(domain_evidence["source_ref"]).hostname or "").casefold().removeprefix("www.")
    if domain_host != company_domain:
        raise BuyerEntityEvidenceError("first_party_domain_source_host_mismatch")
    domain_captured = datetime.fromisoformat(domain_evidence["captured_at"])
    if (current - domain_captured).total_seconds() < -300 or (
        current - domain_captured
    ).total_seconds() > 90 * 86400:
        raise BuyerEntityEvidenceError("first_party_domain_evidence_stale_or_future")
    agreement_registration = _text(
        executed_agreement.get("counterparty_registration_id"),
        "agreement_counterparty_registration_id", maximum=64,
    ).upper()
    agreement_name = _legal_name(
        executed_agreement.get("counterparty_registered_legal_name")
    )
    if agreement_registration != reg_id:
        raise BuyerEntityEvidenceError("agreement_counterparty_registration_mismatch")
    if _uuid_text(executed_agreement.get("buyer_id"), "agreement_buyer_id") != buyer:
        raise BuyerEntityEvidenceError("agreement_buyer_record_mismatch")
    buyer_record_ref = _text(
        executed_agreement.get("buyer_record_ref"), "agreement_buyer_record_ref"
    )
    agreement_email_domain = _domain(executed_agreement.get("buyer_email_domain"))
    if agreement_email_domain != _domain(first_party_domain.get("company_domain")):
        raise BuyerEntityEvidenceError("buyer_email_domain_company_domain_mismatch")
    executed_at = _timestamp(executed_agreement.get("executed_at"), "agreement_executed_at")
    if datetime.fromisoformat(executed_at) > current:
        raise BuyerEntityEvidenceError("agreement_execution_date_in_future")
    if agreement_name != _legal_name(registry_receipt["registered_legal_name"]):
        raise BuyerEntityEvidenceError("agreement_counterparty_legal_name_mismatch")
    if executed_agreement.get("executed") is not True:
        raise BuyerEntityEvidenceError("agreement_not_marked_executed")
    signatory = _text(
        executed_agreement.get("signatory_name"), "agreement_signatory_name"
    )
    if signatory_authority.get("authorised_signatory_name") != signatory:
        raise BuyerEntityEvidenceError("signatory_authority_name_mismatch")
    if signatory_authority.get("authority_scope") != "binds_registered_entity":
        raise BuyerEntityEvidenceError("signatory_authority_scope_not_proven")
    authority_from = datetime.fromisoformat(_timestamp(
        signatory_authority.get("authority_valid_from"), "authority_valid_from"
    ))
    authority_until_raw = signatory_authority.get("authority_valid_until")
    authority_until = (
        datetime.fromisoformat(_timestamp(authority_until_raw, "authority_valid_until"))
        if authority_until_raw else None
    )
    if authority_from > current or (authority_until and authority_until <= current):
        raise BuyerEntityEvidenceError("signatory_authority_outside_validity")
    if first_party_domain.get("company_domain") is None:
        raise BuyerEntityEvidenceError("first_party_company_domain_missing")
    if first_party_domain.get("domain_entity_registration_id") != reg_id:
        raise BuyerEntityEvidenceError("domain_to_registered_entity_link_missing")

    packet = {
        "schema_version": "empire.buyer_entity_evidence_packet.v1",
        "relationship_kind": "contracting_entity",
        "tenant_id": tenant,
        "buyer_id": buyer,
        "entity_id": entity,
        "jurisdiction": jurisdiction_code,
        "registration_id": reg_id,
        "registry_observation": registry_receipt,
        "canonical_entity_record": canonical_entity_receipt,
        "executed_agreement": {
            **agreement,
            "counterparty_registration_id": agreement_registration,
            "counterparty_registered_legal_name": registry_receipt["registered_legal_name"],
            "executed": True,
            "executed_at": executed_at,
            "buyer_id": buyer,
            "buyer_record_ref": buyer_record_ref,
            "buyer_email_domain": agreement_email_domain,
            "signatory_name": signatory,
        },
        "signatory_authority": {
            **authority,
            "authorised_signatory_name": signatory,
            "authority_scope": "binds_registered_entity",
            "authority_valid_from": authority_from.isoformat(),
            "authority_valid_until": authority_until.isoformat() if authority_until else None,
        },
        "first_party_domain": {
            **domain_evidence,
            "company_domain": company_domain,
            "domain_entity_registration_id": reg_id,
        },
        "admission_state": "PENDING_INDEPENDENT_REVIEW",
        "execution_authority": "none",
        "customer_mandate_proven": False,
        "buyer_record_match_proven": False,
        "database_write_performed": False,
    }
    packet["packet_sha256"] = hashlib.sha256(
        json.dumps(packet, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return packet


def admit_buyer_entity_evidence_packet(
    packet: Mapping[str, Any],
    *,
    verify_attestation: AttestationVerifier | None = None,
) -> dict[str, Any]:
    """Admit only when a trusted external verifier approves this exact digest.

    No verifier is configured in this repository today. The default outcome is
    therefore HOLD, regardless of caller-supplied review booleans or identities.
    """
    if not isinstance(packet, Mapping):
        raise BuyerEntityEvidenceError("evidence_packet_required")
    candidate = dict(packet)
    attestation = candidate.pop("review_attestation", None)
    supplied_digest = _digest(candidate.pop("packet_sha256", None), "packet_sha256")
    actual_digest = hashlib.sha256(
        json.dumps(candidate, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    if supplied_digest != actual_digest:
        raise BuyerEntityEvidenceError("evidence_packet_digest_mismatch")
    if candidate.get("schema_version") != "empire.buyer_entity_evidence_packet.v1":
        raise BuyerEntityEvidenceError("evidence_packet_schema_unsupported")
    if candidate.get("relationship_kind") != "contracting_entity":
        raise BuyerEntityEvidenceError("evidence_packet_relationship_unsupported")
    if verify_attestation is None:
        return {
            "status": "HOLD_TRUSTED_REVIEWER_NOT_CONFIGURED",
            "packet_sha256": supplied_digest,
            "admission_state": "PENDING_INDEPENDENT_REVIEW",
            "verified_by": None,
            "verified_at": None,
            "database_write_performed": False,
            "execution_authority": "none",
        }

    if not isinstance(attestation, Mapping):
        return {
            "status": "HOLD_SIGNED_REVIEW_ATTESTATION_MISSING",
            "packet_sha256": supplied_digest,
            "admission_state": "PENDING_INDEPENDENT_REVIEW",
            "verified_by": None,
            "verified_at": None,
            "database_write_performed": False,
            "execution_authority": "none",
        }
    try:
        decision = verify_attestation(supplied_digest, attestation)
    except Exception:
        decision = None
    if not isinstance(decision, Mapping) or (
        decision.get("signature_valid") is not True
        or decision.get("decision") != "APPROVE"
        or decision.get("scope") != "buyer_entity_contracting_binding"
        or decision.get("packet_sha256") != supplied_digest
        or not str(decision.get("reviewer_id") or "").strip()
        or decision.get("reviewer_authorised") is not True
        or decision.get("reviewer_independent") is not True
        or not str(decision.get("attestation_id") or "").strip()
    ):
        return {
            "status": "HOLD_REVIEW_ATTESTATION_INVALID",
            "packet_sha256": supplied_digest,
            "admission_state": "PENDING_INDEPENDENT_REVIEW",
            "verified_by": None,
            "verified_at": None,
            "database_write_performed": False,
            "execution_authority": "none",
        }
    reviewed_at = _timestamp(decision.get("reviewed_at"), "reviewed_at")
    return {
        "status": "VERIFIED_FOR_CONTRACTING_ENTITY_BINDING",
        "packet_sha256": supplied_digest,
        "admission_state": "VERIFIED",
        "verified_by": str(decision["reviewer_id"]).strip(),
        "verified_at": reviewed_at,
        "attestation_id": str(decision["attestation_id"]).strip(),
        "database_write_performed": False,
        "customer_mandate_proven": False,
        "execution_authority": "none",
    }
