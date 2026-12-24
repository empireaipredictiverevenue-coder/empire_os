"""Evidence packet and trusted-review boundary for buyer legal-entity bindings.

Public registry observations, first-party websites and uploaded agreements are
untrusted inputs until an authorised reviewer account attests to the exact
packet digest and separate human-principal independence is proven. Account-ID
difference alone is not sufficient. This module never fetches customer
documents, sends mail, writes a database row or provisions credentials.
"""
from __future__ import annotations

from datetime import datetime, timezone
import base64
import binascii
import hashlib
import hmac
import json
import re
import time
from typing import Any, Callable, Mapping
from urllib.parse import urlsplit

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from empire_os.revenue_crm_signed_auth import (
    EmpireDbCrmMembershipReader,
    EmpireDbHumanPrincipalReader,
)
from empire_os.saas_scale import TenantMembership


class BuyerEntityEvidenceError(ValueError):
    """Buyer/entity evidence packet is malformed or fails closed."""


AttestationVerifier = Callable[[str, Mapping[str, Any], Mapping[str, Any]], Mapping[str, Any]]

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



def derive_tenant_scoped_human_principal_hmac(
    *,
    key: bytes,
    tenant_id: str,
    principal_id: str,
) -> str:
    """Derive a tenant-scoped pseudonymous human-principal identity.

    The principal ID must be an opaque canonical UUID from a trusted
    first-party identity source. The HMAC key is supplied by a protected
    credential provider and is never stored or logged here.
    """
    if not isinstance(key, bytes) or len(key) < 32:
        raise BuyerEntityEvidenceError("human_principal_hmac_key_minimum_32_bytes")
    tenant = _uuid_text(tenant_id, "human_principal_tenant_id")
    principal = _uuid_text(principal_id, "human_principal_id")
    if tenant != tenant_id or principal != principal_id:
        raise BuyerEntityEvidenceError("human_principal_ids_must_be_canonical")
    payload = f"empire-human-principal:v1:{tenant}:{principal}".encode("ascii")
    return hmac.new(key, payload, hashlib.sha256).hexdigest()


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
    evidence_collected_by: str,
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
    collector = _text(evidence_collected_by, "evidence_collected_by", maximum=128)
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
    if buyer_record_ref != "empiredb:buyers:" + buyer:
        raise BuyerEntityEvidenceError("agreement_buyer_record_ref_mismatch")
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
        "evidence_collected_by": collector,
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



def build_buyer_entity_reviewer_verifier(
    *,
    trusted_public_keys: Mapping[str, bytes | Ed25519PublicKey],
    reviewer_ids: Mapping[str, str],
    membership_dsn: str,
    expected_tenant: str,
    now: Callable[[], int] | None = None,
) -> "SignedBuyerEntityReviewerVerifier":
    """Compose existing read-only membership and human-principal readers.

    No keys, DSNs, memberships or authority are provisioned here. Callers must
    supply server-owned trust anchors and a dedicated membership-login DSN.
    The underlying human-principal reader remains unavailable until migration
    079 and its separate EXECUTE grant are approved and applied.
    """
    membership_reader = EmpireDbCrmMembershipReader(membership_dsn)
    authority = BuyerEntityCanonicalReviewerMembership(
        authoritative_reader=membership_reader,
        expected_tenant=expected_tenant,
    )
    principal_reader = EmpireDbHumanPrincipalReader(
        membership_dsn, expected_tenant=expected_tenant,
    )
    return SignedBuyerEntityReviewerVerifier(
        trusted_public_keys=trusted_public_keys,
        reviewer_ids=reviewer_ids,
        load_reviewer_authority=authority,
        load_human_principal=principal_reader,
        now=now,
    )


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
        decision = verify_attestation(supplied_digest, attestation, candidate)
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
        or decision.get("reviewer_human_independence_verified") is not True
        or not isinstance(decision.get("reviewer_independence_evidence_ref"), Mapping)
        or set(decision.get("reviewer_independence_evidence_ref", {})) != {"reviewer", "collector"}
        or any(not isinstance(value, str) or not value.strip()
               for value in decision.get("reviewer_independence_evidence_ref", {}).values())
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
        "reviewer_human_independence_verified": True,
        "reviewer_independence_evidence_ref": dict(decision["reviewer_independence_evidence_ref"]),
        "database_write_performed": False,
        "customer_mandate_proven": False,
        "execution_authority": "none",
    }



class BuyerEntityCanonicalReviewerMembership:
    """Resolve current legal-review authority through canonical tenant membership.

    This adapter accepts only EmpireOS's existing dedicated, least-privilege
    membership reader. It never trusts a roster, token claim or caller role as
    a substitute for the current tenant membership record.
    """

    REVIEWER_ROLE = "legal_identity_reviewer"
    REVIEW_SCOPE = "buyer_entity_contracting_binding"

    def __init__(
        self,
        *,
        authoritative_reader: EmpireDbCrmMembershipReader,
        expected_tenant: str,
    ) -> None:
        if type(authoritative_reader) is not EmpireDbCrmMembershipReader:
            raise ValueError("existing_canonical_membership_reader_required")
        tenant = _uuid_text(expected_tenant, "reviewer_tenant_id")
        if tenant != expected_tenant:
            raise ValueError("canonical_reviewer_tenant_required")
        self._reader = authoritative_reader
        self._tenant = tenant

    def __call__(self, reviewer_id: str, tenant_id: str) -> Mapping[str, Any] | None:
        if (
            not isinstance(reviewer_id, str) or not reviewer_id.strip()
            or tenant_id != self._tenant
        ):
            return None
        try:
            membership = self._reader(reviewer_id, self._tenant)
            if (
                not isinstance(membership, TenantMembership)
                or membership.user_id != reviewer_id
                or membership.tenant_id != self._tenant
                or membership.status != "active"
                or membership.role != self.REVIEWER_ROLE
                or membership.can(self.REVIEW_SCOPE) is not True
                or membership.can("read") is not False
                or membership.can("admin") is not False
                or membership.can("manage_members") is not False
                or membership.can("operate") is not False
            ):
                return None
            return {
                "reviewer_id": reviewer_id,
                "active": True,
                "role": self.REVIEWER_ROLE,
                "scopes": [self.REVIEW_SCOPE],
            }
        except Exception:
            return None


class SignedBuyerEntityReviewerVerifier:
    """Pinned Ed25519 verifier with separate trusted human-principal resolution.

    The membership reader proves the reviewer's current tenant role. A second,
    server-owned resolver must bind both reviewer and collector account IDs to
    verified human-principal hashes. Missing, stale, malformed or equal
    principals fail closed; account-ID difference alone is insufficient.
    """

    ISSUER = "empire-os"
    AUDIENCE = "empire-buyer-entity-review"
    SCOPE = "buyer_entity_contracting_binding"
    MAX_TOKEN_BYTES = 4096
    MAX_LIFETIME_SECONDS = 900
    CLOCK_SKEW_SECONDS = 30

    def __init__(
        self,
        *,
        trusted_public_keys: Mapping[str, bytes | Ed25519PublicKey],
        reviewer_ids: Mapping[str, str],
        load_reviewer_authority: Callable[[str, str], Mapping[str, Any] | None],
        load_human_principal: Callable[[str, str], Mapping[str, Any] | None] | None = None,
        now: Callable[[], int] | None = None,
    ) -> None:
        if not trusted_public_keys or set(trusted_public_keys) != set(reviewer_ids):
            raise ValueError("pinned buyer-entity reviewer keys and identities required")
        if not callable(load_reviewer_authority):
            raise ValueError("trusted current reviewer-authority lookup required")
        if not callable(load_human_principal):
            raise ValueError("trusted human-principal resolver required")
        self._keys: dict[str, Ed25519PublicKey] = {}
        self._reviewers: dict[str, str] = {}
        for key_id, material in trusted_public_keys.items():
            if not isinstance(key_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", key_id):
                raise ValueError("invalid buyer-entity reviewer key ID")
            reviewer_id = _text(reviewer_ids[key_id], "reviewer_id", maximum=128)
            if isinstance(material, Ed25519PublicKey):
                public_key = material
            elif isinstance(material, bytes) and len(material) == 32:
                public_key = Ed25519PublicKey.from_public_bytes(material)
            else:
                raise ValueError("invalid pinned buyer-entity Ed25519 public key")
            self._keys[key_id] = public_key
            self._reviewers[key_id] = reviewer_id
        self._now = now or (lambda: int(time.time()))
        self._load_reviewer_authority = load_reviewer_authority
        self._load_human_principal = load_human_principal

    @staticmethod
    def _decode(segment: str, maximum: int) -> bytes:
        if (
            not isinstance(segment, str) or not segment or "=" in segment
            or not re.fullmatch(r"[A-Za-z0-9_-]+", segment)
            or len(segment) > maximum * 2
        ):
            raise ValueError("invalid reviewer token segment")
        try:
            raw = base64.b64decode(
                segment + ("=" * (-len(segment) % 4)),
                altchars=b"-_", validate=True,
            )
        except (binascii.Error, ValueError) as exc:
            raise ValueError("invalid reviewer token encoding") from exc
        if (
            len(raw) > maximum
            or base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii") != segment
        ):
            raise ValueError("noncanonical reviewer token segment")
        return raw

    @staticmethod
    def _json_object(raw: bytes) -> dict[str, Any]:
        def no_duplicates(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError("duplicate reviewer token claim")
                result[key] = value
            return result
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=no_duplicates,
            parse_constant=lambda _: (_ for _ in ()).throw(
                ValueError("invalid reviewer token constant")
            ),
        )
        if not isinstance(value, dict):
            raise ValueError("reviewer token object required")
        return value

    def __call__(
        self,
        packet_sha256: str,
        attestation: Mapping[str, Any],
        packet: Mapping[str, Any],
    ) -> dict[str, Any]:
        if not isinstance(attestation, Mapping) or set(attestation) != {"token"}:
            raise ValueError("signed reviewer token required")
        token = attestation.get("token")
        if not isinstance(token, str) or len(token) > self.MAX_TOKEN_BYTES:
            raise ValueError("invalid signed reviewer token")
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("malformed signed reviewer token")
        header = self._json_object(self._decode(parts[0], 384))
        if set(header) != {"alg", "typ", "kid"}:
            raise ValueError("unexpected reviewer token headers")
        if header.get("alg") != "EdDSA" or header.get("typ") != "JWT":
            raise ValueError("unsupported reviewer token algorithm")
        key_id = header.get("kid")
        if not isinstance(key_id, str) or key_id not in self._keys:
            raise ValueError("untrusted reviewer signing key")
        signature = self._decode(parts[2], 64)
        if len(signature) != 64:
            raise ValueError("invalid reviewer signature length")
        try:
            self._keys[key_id].verify(
                signature, (parts[0] + "." + parts[1]).encode("ascii")
            )
        except (InvalidSignature, ValueError) as exc:
            raise ValueError("invalid reviewer signature") from exc

        claims = self._json_object(self._decode(parts[1], 2048))
        required = {
            "iss", "aud", "sub", "tenant_id", "decision", "scope", "packet_sha256",
            "evidence_collected_by", "iat", "nbf", "exp", "jti",
        }
        if set(claims) != required:
            raise ValueError("unexpected reviewer token claims")
        if (
            claims["iss"] != self.ISSUER
            or claims["aud"] != self.AUDIENCE
            or claims["decision"] != "APPROVE"
            or claims["scope"] != self.SCOPE
            or claims["packet_sha256"] != packet_sha256
        ):
            raise ValueError("reviewer token scope or packet digest mismatch")
        reviewer_id = self._reviewers[key_id]
        if claims["sub"] != reviewer_id:
            raise ValueError("reviewer identity does not match pinned key")
        packet_tenant = _uuid_text(packet.get("tenant_id"), "packet_tenant_id")
        if claims["tenant_id"] != packet_tenant:
            raise ValueError("reviewer token tenant does not match evidence packet")
        collector = str(packet.get("evidence_collected_by") or "").strip()
        if (
            not collector
            or claims["evidence_collected_by"] != collector
            or reviewer_id == collector
        ):
            raise ValueError("reviewer is not independent of evidence collector")
        if (
            not isinstance(claims["jti"], str)
            or not re.fullmatch(r"[A-Za-z0-9_-]{16,128}", claims["jti"])
        ):
            raise ValueError("invalid reviewer attestation ID")
        timestamps = (claims["iat"], claims["nbf"], claims["exp"])
        if any(type(value) is not int for value in timestamps):
            raise ValueError("integer reviewer token timestamps required")
        issued, not_before, expires = timestamps
        now = int(self._now())
        if (
            expires <= issued
            or expires - issued > self.MAX_LIFETIME_SECONDS
            or issued > now + self.CLOCK_SKEW_SECONDS
            or not_before > now + self.CLOCK_SKEW_SECONDS
            or expires <= now - self.CLOCK_SKEW_SECONDS
            or not_before > expires
        ):
            raise ValueError("expired or invalid reviewer token lifetime")
        try:
            authority = self._load_reviewer_authority(reviewer_id, packet_tenant)
        except Exception as exc:
            raise ValueError("current reviewer authority unavailable") from exc
        scopes = authority.get("scopes") if isinstance(authority, Mapping) else None
        if (
            not isinstance(authority, Mapping)
            or authority.get("reviewer_id") != reviewer_id
            or authority.get("active") is not True
            or authority.get("role") != "legal_identity_reviewer"
            or not isinstance(scopes, (list, tuple, set, frozenset))
            or self.SCOPE not in scopes
        ):
            raise ValueError("current legal identity reviewer authority required")
        def principal(subject: str) -> Mapping[str, Any]:
            try:
                record = self._load_human_principal(subject, packet_tenant)
            except Exception as exc:
                raise ValueError("trusted human-principal lookup unavailable") from exc
            required_principal_fields = {
                "subject", "tenant_id", "principal_id_hmac_sha256",
                "evidence_ref", "verified_at", "verified_by", "active",
            }
            if (
                not isinstance(record, Mapping)
                or set(record) != required_principal_fields
                or record.get("subject") != subject
                or record.get("tenant_id") != packet_tenant
                or record.get("active") is not True
                or not isinstance(record.get("principal_id_hmac_sha256"), str)
                or not _HEX_SHA256.fullmatch(record["principal_id_hmac_sha256"])
                or not isinstance(record.get("verified_by"), str)
                or not re.fullmatch(r"[A-Za-z0-9:@._/-]{1,128}", record["verified_by"])
                or record["verified_by"] == subject
            ):
                raise ValueError("verified tenant-bound human principal required")
            evidence_ref = _text(record.get("evidence_ref"), "human_principal_evidence_ref")
            verified_at = datetime.fromisoformat(
                _timestamp(record.get("verified_at"), "human_principal_verified_at")
            )
            if verified_at > datetime.fromtimestamp(now, timezone.utc):
                raise ValueError("human-principal evidence is future dated")
            return {
                "principal_id_hmac_sha256": record["principal_id_hmac_sha256"],
                "evidence_ref": evidence_ref,
            }
        reviewer_principal = principal(reviewer_id)
        collector_principal = principal(collector)
        if reviewer_principal["principal_id_hmac_sha256"] == collector_principal["principal_id_hmac_sha256"]:
            raise ValueError("reviewer and evidence collector share human principal")
        reviewed_at = datetime.fromtimestamp(issued, timezone.utc).isoformat()
        return {
            "signature_valid": True,
            "decision": "APPROVE",
            "scope": self.SCOPE,
            "packet_sha256": packet_sha256,
            "reviewer_id": reviewer_id,
            "reviewer_authorised": True,
            "reviewer_independent": True,
            "reviewer_account_distinct_from_collector": True,
            "reviewer_human_independence_verified": True,
            "reviewer_independence_evidence_ref": {
                "reviewer": reviewer_principal["evidence_ref"],
                "collector": collector_principal["evidence_ref"],
            },
            "reviewed_at": reviewed_at,
            "attestation_id": claims["jti"],
        }
