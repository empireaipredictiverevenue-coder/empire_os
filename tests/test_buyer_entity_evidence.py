from copy import deepcopy
import hashlib
from uuid import NAMESPACE_URL, uuid5

import pytest

from empire_os import buyer_entity_evidence as evidence
from empire_os import companies_house_identity as companies_house
from empire_os.revenue_crm_signed_auth import (
    EmpireDbCrmMembershipReader,
    EmpireDbHumanPrincipalReader,
)
from empire_os.saas_scale import ROLE_PERMISSIONS, TenantMembership


TENANT = "00000000-0000-0000-0000-000000000101"
BUYER = "00000000-0000-0000-0000-000000000201"
ENTITY = "00000000-0000-0000-0000-000000000301"
REGISTRATION = "12345678"
LEGAL_NAME = "Example Solar Limited"


def registry_observation(**overrides):
    result = {
        "status": "REGISTRY_OBSERVED",
        "jurisdiction": "GB",
        "registry": "companies_house",
        "company_number": REGISTRATION,
        "registered_legal_name": LEGAL_NAME,
        "company_status": "active",
        "source_url": "https://find-and-update.company-information.service.gov.uk/company/12345678",
        "captured_at": "2026-12-21T10:00:00+00:00",
        "payload_sha256": "a" * 64,
        "source_adapter": "companies_house_exact_company_number",
        "exact_identifier_match": True,
        "authoritative_registry_observation": True,
        "buyer_authority_proven": False,
    }
    result.update(overrides)
    return result


def canonical_entity_record(**overrides):
    result = {
        "entity_id": ENTITY,
        "registration_id": REGISTRATION,
        "registered_legal_name": LEGAL_NAME,
        "source_ref": "empiredb:business_entities:" + ENTITY,
        "content_sha256": "e" * 64,
        "captured_at": "2026-12-21T10:00:00+00:00",
    }
    result.update(overrides)
    return result


def agreement(**overrides):
    result = {
        "evidence_kind": "executed_counterparty_agreement",
        "source_ref": "https://evidence.example/agreement/1",
        "content_sha256": "b" * 64,
        "captured_at": "2026-12-21T10:01:00+00:00",
        "review_note_ref": "review-note:agreement-1",
        "counterparty_registration_id": REGISTRATION,
        "counterparty_registered_legal_name": LEGAL_NAME,
        "executed": True,
        "executed_at": "2026-12-20T10:00:00+00:00",
        "buyer_id": BUYER,
        "buyer_record_ref": "empiredb:buyers:" + BUYER,
        "buyer_email_domain": "example-solar.co.uk",
        "signatory_name": "Jane Smith",
    }
    result.update(overrides)
    return result


def authority(**overrides):
    result = {
        "evidence_kind": "signatory_authority",
        "source_ref": "https://evidence.example/authority/1",
        "content_sha256": "c" * 64,
        "captured_at": "2026-12-21T10:02:00+00:00",
        "review_note_ref": "review-note:authority-1",
        "authorised_signatory_name": "Jane Smith",
        "authority_scope": "binds_registered_entity",
        "authority_valid_from": "2026-01-01T00:00:00+00:00",
        "authority_valid_until": "2027-01-01T00:00:00+00:00",
    }
    result.update(overrides)
    return result


def domain(**overrides):
    result = {
        "evidence_kind": "first_party_domain_control",
        "source_ref": "https://example-solar.co.uk/legal",
        "content_sha256": "d" * 64,
        "captured_at": "2026-12-21T10:03:00+00:00",
        "review_note_ref": "review-note:domain-1",
        "company_domain": "example-solar.co.uk",
        "domain_entity_registration_id": REGISTRATION,
    }
    result.update(overrides)
    return result



def human_principal(subject, tenant_id):
    """Test-only trusted identity resolver; never a production identity source."""
    return {
        "subject": subject,
        "tenant_id": tenant_id,
        "principal_id_hmac_sha256": evidence.derive_tenant_scoped_human_principal_hmac(
            key=b"fixture-only-key-material-32-bytes!!",
            tenant_id=tenant_id,
            principal_id=str(uuid5(NAMESPACE_URL, "fixture-human-principal:" + subject)),
        ),
        "evidence_ref": "fixture:human-principal:" + subject,
        "verified_at": "2026-01-01T00:00:00+00:00",
        "verified_by": "fixture:identity-verifier",
        "active": True,
    }

def packet(**overrides):
    args = {
        "tenant_id": TENANT,
        "buyer_id": BUYER,
        "entity_id": ENTITY,
        "jurisdiction": "GB",
        "registration_id": REGISTRATION,
        "registry_observation": registry_observation(),
        "executed_agreement": agreement(),
        "signatory_authority": authority(),
        "first_party_domain": domain(),
        "canonical_entity_record": canonical_entity_record(),
        "evidence_collected_by": "intake-operator:buyer-onboarding",
    }
    args.update(overrides)
    return evidence.build_buyer_entity_evidence_packet(**args)


def test_exact_companies_house_lookup_uses_identifier_endpoint_and_returns_hashed_observation(monkeypatch):
    calls = []

    def fake_request(path, *, params=None, api_key, timeout=8.0):
        calls.append((path, params))
        assert params is None
        return {
            "company_number": REGISTRATION,
            "company_name": LEGAL_NAME,
            "company_status": "active",
            "type": "ltd",
            "date_of_creation": "2018-01-01",
            "registered_office_address": {"locality": "London"},
        }

    monkeypatch.setattr(companies_house, "_request_json", fake_request)
    result = companies_house.fetch_company_by_exact_number(
        company_number="12345678", api_key="test-key",
    )

    assert calls == [("/company/12345678", None)]
    assert result["status"] == "REGISTRY_OBSERVED"
    assert result["exact_identifier_match"] is True
    assert result["authoritative_registry_observation"] is True
    assert result["buyer_record_match_proven"] is False
    assert result["signatory_authority_proven"] is False
    assert len(result["payload_sha256"]) == 64


def test_exact_companies_house_lookup_rejects_wrong_returned_identifier(monkeypatch):
    monkeypatch.setattr(
        companies_house, "_request_json",
        lambda *args, **kwargs: {
            "company_number": "87654321",
            "company_name": LEGAL_NAME,
            "company_status": "active",
        },
    )
    result = companies_house.fetch_company_by_exact_number(
        company_number=REGISTRATION, api_key="test-key",
    )
    assert result["status"] == "IDENTITY_MISMATCH"
    assert result["buyer_authority_proven"] is False


def test_exact_companies_house_lookup_requires_exact_number_and_api_key(monkeypatch):
    monkeypatch.delenv("COMPANIES_HOUSE_API_KEY", raising=False)
    result = companies_house.fetch_company_by_exact_number(
        company_number="Example Solar Ltd",
    )
    assert result["status"] == "BLOCKED"


def test_packet_is_digest_bound_and_never_self_approves():
    result = packet()
    assert result["admission_state"] == "PENDING_INDEPENDENT_REVIEW"
    assert result["relationship_kind"] == "contracting_entity"
    assert result["customer_mandate_proven"] is False
    assert result["execution_authority"] == "none"
    assert result["database_write_performed"] is False
    admitted = evidence.admit_buyer_entity_evidence_packet(result)
    assert admitted["status"] == "HOLD_TRUSTED_REVIEWER_NOT_CONFIGURED"
    assert admitted["admission_state"] == "PENDING_INDEPENDENT_REVIEW"


@pytest.mark.parametrize("registry,expected", [
    ({"exact_identifier_match": False}, "registry_identifier_not_exact"),
    ({"status": "REGISTRY_STATUS_NOT_ACTIVE"}, "registry_company_not_active"),
    ({"company_number": "87654321"}, "registry_registration_id_mismatch"),
    ({"jurisdiction": "US"}, "registry_jurisdiction_mismatch"),
    ({"company_status": "dissolved"}, "registry_company_not_active"),
    ({"source_adapter": "fuzzy_company_name_search"}, "uk_registry_exact_number_adapter_required"),
])
def test_packet_rejects_weak_or_mismatched_registry_observation(registry, expected):
    merged = registry_observation()
    merged.update(registry)
    with pytest.raises(evidence.BuyerEntityEvidenceError, match=expected):
        packet(registry_observation=merged)


@pytest.mark.parametrize("agreement_override,expected", [
    ({"executed": False}, "agreement_not_marked_executed"),
    ({"counterparty_registration_id": "87654321"}, "agreement_counterparty_registration_mismatch"),
    ({"counterparty_registered_legal_name": "Example Solar Services Limited"}, "agreement_counterparty_legal_name_mismatch"),
    ({"signatory_name": "Other Person"}, "signatory_authority_name_mismatch"),
])
def test_packet_rejects_unexecuted_or_wrong_counterparty_agreement(agreement_override, expected):
    with pytest.raises(evidence.BuyerEntityEvidenceError, match=expected):
        packet(executed_agreement=agreement(**agreement_override))


@pytest.mark.parametrize("authority_override,expected", [
    ({"authorised_signatory_name": "Other Person"}, "signatory_authority_name_mismatch"),
    ({"authority_scope": "director_named_in_registry_only"}, "signatory_authority_scope_not_proven"),
])
def test_packet_rejects_unproven_signatory_authority(authority_override, expected):
    with pytest.raises(evidence.BuyerEntityEvidenceError, match=expected):
        packet(signatory_authority=authority(**authority_override))


def test_packet_rejects_missing_domain_to_entity_corroboration():
    with pytest.raises(evidence.BuyerEntityEvidenceError, match="domain_to_registered_entity_link_missing"):
        packet(first_party_domain=domain(domain_entity_registration_id="87654321"))
    with pytest.raises(evidence.BuyerEntityEvidenceError, match="first_party_domain_source_host_mismatch"):
        packet(first_party_domain=domain(source_ref="https://attacker.example/legal"))


def test_packet_rejects_untrusted_source_urls_and_malformed_hashes():
    with pytest.raises(evidence.BuyerEntityEvidenceError, match="must_be_https_source"):
        packet(executed_agreement=agreement(source_ref="http://evidence.example/agreement"))
    with pytest.raises(evidence.BuyerEntityEvidenceError, match="must_be_sha256"):
        packet(signatory_authority=authority(content_sha256="not-a-hash"))


def test_packet_rejects_naive_timestamps():
    with pytest.raises(evidence.BuyerEntityEvidenceError, match="timezone_aware"):
        packet(first_party_domain=domain(captured_at="2026-12-21T10:00:00"))


def test_packet_digest_tampering_is_rejected_even_if_attestation_is_present():
    result = packet()
    tampered = deepcopy(result)
    tampered["executed_agreement"]["counterparty_registration_id"] = "87654321"
    tampered["review_attestation"] = {"signature": "caller-asserted"}
    with pytest.raises(evidence.BuyerEntityEvidenceError, match="digest_mismatch"):
        evidence.admit_buyer_entity_evidence_packet(tampered)


def test_unsigned_or_invalid_attestation_cannot_mark_binding_verified():
    result = packet()
    result["review_attestation"] = {"signature": "not-a-signature"}
    decision = evidence.admit_buyer_entity_evidence_packet(
        result, verify_attestation=lambda digest, attestation, packet: {
            "signature_valid": False,
        },
    )
    assert decision["status"] == "HOLD_REVIEW_ATTESTATION_INVALID"
    assert decision["admission_state"] == "PENDING_INDEPENDENT_REVIEW"


def test_verified_state_requires_trusted_attestation_over_exact_packet_digest():
    result = packet()
    result["review_attestation"] = {"signature": "opaque-signed-attestation"}

    def trusted_verifier(digest, attestation, packet):
        assert digest == result["packet_sha256"]
        assert attestation["signature"] == "opaque-signed-attestation"
        return {
            "signature_valid": True,
            "decision": "APPROVE",
            "scope": "buyer_entity_contracting_binding",
            "packet_sha256": digest,
            "reviewer_id": "trusted-reviewer:legal-ops-1",
            "reviewer_authorised": True,
            "reviewer_independent": True,
            "reviewer_human_independence_verified": True,
            "reviewer_independence_evidence_ref": {
                "reviewer": "fixture:reviewer-principal",
                "collector": "fixture:collector-principal",
            },
            "reviewed_at": "2026-12-21T11:00:00+00:00",
            "attestation_id": "attestation:abc123",
        }

    decision = evidence.admit_buyer_entity_evidence_packet(
        result, verify_attestation=trusted_verifier,
    )
    assert decision["status"] == "VERIFIED_FOR_CONTRACTING_ENTITY_BINDING"
    assert decision["admission_state"] == "VERIFIED"
    assert decision["verified_by"] == "trusted-reviewer:legal-ops-1"
    assert decision["reviewer_human_independence_verified"] is True
    assert set(decision["reviewer_independence_evidence_ref"]) == {"reviewer", "collector"}
    assert decision["database_write_performed"] is False
    assert decision["customer_mandate_proven"] is False
    assert decision["execution_authority"] == "none"


def test_attestation_must_bind_exact_digest_scope_and_reviewer():
    result = packet()
    result["review_attestation"] = {"signature": "signed"}
    bad = {
        "signature_valid": True,
        "decision": "APPROVE",
        "scope": "buyer_entity_contracting_binding",
        "packet_sha256": "0" * 64,
        "reviewer_id": "reviewer:1",
        "reviewer_authorised": True,
        "reviewer_independent": True,
        "reviewed_at": "2026-12-21T11:00:00+00:00",
        "attestation_id": "attestation:1",
    }
    decision = evidence.admit_buyer_entity_evidence_packet(
        result, verify_attestation=lambda digest, attestation, packet: bad,
    )
    assert decision["status"] == "HOLD_REVIEW_ATTESTATION_INVALID"


def test_caller_cannot_supply_a_verified_boolean_as_admission():
    result = packet()
    result["verified"] = True
    result["review_attestation"] = {"signature": "forged"}
    with pytest.raises(evidence.BuyerEntityEvidenceError, match="digest_mismatch"):
        evidence.admit_buyer_entity_evidence_packet(result)


def test_packet_rejects_wrong_buyer_record_and_nonmatching_email_domain():
    with pytest.raises(evidence.BuyerEntityEvidenceError, match="agreement_buyer_record_mismatch"):
        packet(executed_agreement=agreement(
            buyer_id="00000000-0000-0000-0000-000000000999",
        ))
    with pytest.raises(evidence.BuyerEntityEvidenceError, match="buyer_email_domain_company_domain_mismatch"):
        packet(executed_agreement=agreement(buyer_email_domain="other.example"))


def test_packet_rejects_stale_registry_and_expired_signatory_authority():
    from datetime import datetime, timezone
    current = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
    stale = registry_observation(captured_at="2026-10-01T00:00:00+00:00")
    with pytest.raises(evidence.BuyerEntityEvidenceError, match="registry_observation_stale_or_future"):
        packet(registry_observation=stale, now=current)
    expired = authority(authority_valid_until="2026-12-21T11:59:00+00:00")
    with pytest.raises(evidence.BuyerEntityEvidenceError, match="signatory_authority_outside_validity"):
        packet(signatory_authority=expired, now=current)


def test_packet_rejects_future_agreement_execution_date():
    with pytest.raises(evidence.BuyerEntityEvidenceError, match="agreement_execution_date_in_future"):
        packet(executed_agreement=agreement(
            executed_at="2027-01-01T00:00:00+00:00",
        ))


def test_packet_rejects_canonical_entity_record_mismatch():
    with pytest.raises(evidence.BuyerEntityEvidenceError, match="canonical_entity_id_mismatch"):
        packet(canonical_entity_record=canonical_entity_record(
            entity_id="00000000-0000-0000-0000-000000000999",
        ))
    with pytest.raises(evidence.BuyerEntityEvidenceError, match="canonical_entity_registration_mismatch"):
        packet(canonical_entity_record=canonical_entity_record(
            registration_id="87654321",
        ))
    with pytest.raises(evidence.BuyerEntityEvidenceError, match="canonical_entity_legal_name_mismatch"):
        packet(canonical_entity_record=canonical_entity_record(
            registered_legal_name="Different Company Limited",
        ))


def _signed_review_token(private_key, *, kid, claims):
    import base64
    import json
    header = {"alg": "EdDSA", "typ": "JWT", "kid": kid}
    def encode(value):
        raw = json.dumps(
            value, sort_keys=True, separators=(",", ":"),
        ).encode("utf-8")
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    head = encode(header)
    body = encode(claims)
    signing_input = (head + "." + body).encode("ascii")
    signature = private_key.sign(signing_input)
    encoded_signature = base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")
    return head + "." + body + "." + encoded_signature


def test_pinned_ed25519_reviewer_verifier_accepts_only_distinct_human_principals():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        Encoding.Raw, PublicFormat.Raw,
    )
    now = 1_798_000_000
    verifier = evidence.SignedBuyerEntityReviewerVerifier(
        trusted_public_keys={"legal-review-2026": public_key},
        reviewer_ids={"legal-review-2026": "reviewer:legal-ops-1"},
        load_human_principal=human_principal,
        load_reviewer_authority=lambda reviewer_id, tenant_id: {
            "reviewer_id": reviewer_id,
            "active": True,
            "role": "legal_identity_reviewer",
            "scopes": ["buyer_entity_contracting_binding"],
        },
        now=lambda: now,
    )
    result = packet()
    claims = {
        "iss": "empire-os",
        "aud": "empire-buyer-entity-review",
        "sub": "reviewer:legal-ops-1",
        "tenant_id": TENANT,
        "decision": "APPROVE",
        "scope": "buyer_entity_contracting_binding",
        "packet_sha256": result["packet_sha256"],
        "evidence_collected_by": "intake-operator:buyer-onboarding",
        "iat": now,
        "nbf": now,
        "exp": now + 300,
        "jti": "review-attestation-000001",
    }
    result["review_attestation"] = {
        "token": _signed_review_token(
            private_key, kid="legal-review-2026", claims=claims,
        ),
    }
    verified_signature = verifier(
        result["packet_sha256"], result["review_attestation"], result,
    )
    assert verified_signature["signature_valid"] is True
    assert verified_signature["reviewer_account_distinct_from_collector"] is True
    assert verified_signature["reviewer_independent"] is True
    assert verified_signature["reviewer_human_independence_verified"] is True
    assert set(verified_signature["reviewer_independence_evidence_ref"]) == {"reviewer", "collector"}
    admitted = evidence.admit_buyer_entity_evidence_packet(
        result, verify_attestation=verifier,
    )
    assert admitted["status"] == "VERIFIED_FOR_CONTRACTING_ENTITY_BINDING"
    assert admitted["verified_by"] == "reviewer:legal-ops-1"
    assert admitted["reviewer_human_independence_verified"] is True
    assert set(admitted["reviewer_independence_evidence_ref"]) == {"reviewer", "collector"}
    assert admitted["database_write_performed"] is False
    assert admitted["database_write_performed"] is False


def test_pinned_ed25519_reviewer_verifier_rejects_collector_as_reviewer():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        Encoding.Raw, PublicFormat.Raw,
    )
    now = 1_798_000_000
    verifier = evidence.SignedBuyerEntityReviewerVerifier(
        trusted_public_keys={"reviewer-key": public_key},
        reviewer_ids={"reviewer-key": "intake-operator:buyer-onboarding"},
        load_human_principal=human_principal,
        load_reviewer_authority=lambda reviewer_id, tenant_id: {
            "reviewer_id": reviewer_id,
            "active": True,
            "role": "legal_identity_reviewer",
            "scopes": ["buyer_entity_contracting_binding"],
        },
        now=lambda: now,
    )
    result = packet()
    claims = {
        "iss": "empire-os",
        "aud": "empire-buyer-entity-review",
        "sub": "intake-operator:buyer-onboarding",
        "tenant_id": TENANT,
        "decision": "APPROVE",
        "scope": "buyer_entity_contracting_binding",
        "packet_sha256": result["packet_sha256"],
        "evidence_collected_by": "intake-operator:buyer-onboarding",
        "iat": now,
        "nbf": now,
        "exp": now + 300,
        "jti": "review-attestation-000002",
    }
    result["review_attestation"] = {
        "token": _signed_review_token(
            private_key, kid="reviewer-key", claims=claims,
        ),
    }
    decision = evidence.admit_buyer_entity_evidence_packet(
        result, verify_attestation=verifier,
    )
    assert decision["status"] == "HOLD_REVIEW_ATTESTATION_INVALID"
    assert decision["admission_state"] == "PENDING_INDEPENDENT_REVIEW"


def test_pinned_ed25519_reviewer_verifier_rejects_expired_token():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    signing_key = Ed25519PrivateKey.generate()
    public_key = signing_key.public_key().public_bytes(
        Encoding.Raw, PublicFormat.Raw,
    )
    now = 1_798_000_000
    verifier = evidence.SignedBuyerEntityReviewerVerifier(
        trusted_public_keys={"pinned-key": public_key},
        reviewer_ids={"pinned-key": "reviewer:legal-ops-2"},
        load_human_principal=human_principal,
        load_reviewer_authority=lambda reviewer_id, tenant_id: {
            "reviewer_id": reviewer_id,
            "active": True,
            "role": "legal_identity_reviewer",
            "scopes": ["buyer_entity_contracting_binding"],
        },
        now=lambda: now,
    )
    result = packet()
    claims = {
        "iss": "empire-os",
        "aud": "empire-buyer-entity-review",
        "sub": "reviewer:legal-ops-2",
        "tenant_id": TENANT,
        "decision": "APPROVE",
        "scope": "buyer_entity_contracting_binding",
        "packet_sha256": result["packet_sha256"],
        "evidence_collected_by": "intake-operator:buyer-onboarding",
        "iat": now - 600,
        "nbf": now - 600,
        "exp": now - 60,
        "jti": "review-attestation-000003",
    }
    result["review_attestation"] = {
        "token": _signed_review_token(
            signing_key, kid="pinned-key", claims=claims,
        ),
    }
    decision = evidence.admit_buyer_entity_evidence_packet(
        result, verify_attestation=verifier,
    )
    assert decision["status"] == "HOLD_REVIEW_ATTESTATION_INVALID"


def test_packet_rejects_agreement_reference_not_bound_to_canonical_buyer():
    with pytest.raises(evidence.BuyerEntityEvidenceError, match="agreement_buyer_record_ref_mismatch"):
        packet(executed_agreement=agreement(
            buyer_record_ref="empiredb:buyers:00000000-0000-0000-0000-000000000999",
        ))


def test_pinned_ed25519_reviewer_verifier_rejects_unpinned_signing_key():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    pinned_key = Ed25519PrivateKey.generate()
    untrusted_key = Ed25519PrivateKey.generate()
    public_key = pinned_key.public_key().public_bytes(
        Encoding.Raw, PublicFormat.Raw,
    )
    now = 1_798_000_000
    verifier = evidence.SignedBuyerEntityReviewerVerifier(
        trusted_public_keys={"pinned-key": public_key},
        reviewer_ids={"pinned-key": "reviewer:legal-ops-3"},
        load_human_principal=human_principal,
        load_reviewer_authority=lambda reviewer_id, tenant_id: {
            "reviewer_id": reviewer_id,
            "active": True,
            "role": "legal_identity_reviewer",
            "scopes": ["buyer_entity_contracting_binding"],
        },
        now=lambda: now,
    )
    result = packet()
    claims = {
        "iss": "empire-os",
        "aud": "empire-buyer-entity-review",
        "sub": "reviewer:legal-ops-3",
        "tenant_id": TENANT,
        "decision": "APPROVE",
        "scope": "buyer_entity_contracting_binding",
        "packet_sha256": result["packet_sha256"],
        "evidence_collected_by": "intake-operator:buyer-onboarding",
        "iat": now,
        "nbf": now,
        "exp": now + 300,
        "jti": "review-attestation-000004",
    }
    result["review_attestation"] = {
        "token": _signed_review_token(
            untrusted_key, kid="pinned-key", claims=claims,
        ),
    }
    decision = evidence.admit_buyer_entity_evidence_packet(
        result, verify_attestation=verifier,
    )
    assert decision["status"] == "HOLD_REVIEW_ATTESTATION_INVALID"


def test_pinned_ed25519_reviewer_verifier_rechecks_live_reviewer_authority():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        Encoding.Raw, PublicFormat.Raw,
    )
    now = 1_798_000_000
    verifier = evidence.SignedBuyerEntityReviewerVerifier(
        trusted_public_keys={"reviewer-key": public_key},
        reviewer_ids={"reviewer-key": "reviewer:legal-ops-4"},
        load_human_principal=human_principal,
        load_reviewer_authority=lambda reviewer_id, tenant_id: {
            "reviewer_id": reviewer_id,
            "active": False,
            "role": "legal_identity_reviewer",
            "scopes": ["buyer_entity_contracting_binding"],
        },
        now=lambda: now,
    )
    result = packet()
    claims = {
        "iss": "empire-os",
        "aud": "empire-buyer-entity-review",
        "sub": "reviewer:legal-ops-4",
        "tenant_id": TENANT,
        "decision": "APPROVE",
        "scope": "buyer_entity_contracting_binding",
        "packet_sha256": result["packet_sha256"],
        "evidence_collected_by": "intake-operator:buyer-onboarding",
        "iat": now,
        "nbf": now,
        "exp": now + 300,
        "jti": "review-attestation-000005",
    }
    result["review_attestation"] = {
        "token": _signed_review_token(
            private_key, kid="reviewer-key", claims=claims,
        ),
    }
    decision = evidence.admit_buyer_entity_evidence_packet(
        result, verify_attestation=verifier,
    )
    assert decision["status"] == "HOLD_REVIEW_ATTESTATION_INVALID"


def test_reviewer_authority_scope_must_be_a_structured_exact_scope_list():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        Encoding.Raw, PublicFormat.Raw,
    )
    now = 1_798_000_000
    verifier = evidence.SignedBuyerEntityReviewerVerifier(
        trusted_public_keys={"reviewer-key": public_key},
        reviewer_ids={"reviewer-key": "reviewer:legal-ops-5"},
        load_human_principal=human_principal,
        load_reviewer_authority=lambda reviewer_id, tenant_id: {
            "reviewer_id": reviewer_id,
            "active": True,
            "role": "legal_identity_reviewer",
            "scopes": "not-buyer_entity_contracting_binding",
        },
        now=lambda: now,
    )
    result = packet()
    claims = {
        "iss": "empire-os",
        "aud": "empire-buyer-entity-review",
        "sub": "reviewer:legal-ops-5",
        "tenant_id": TENANT,
        "decision": "APPROVE",
        "scope": "buyer_entity_contracting_binding",
        "packet_sha256": result["packet_sha256"],
        "evidence_collected_by": "intake-operator:buyer-onboarding",
        "iat": now,
        "nbf": now,
        "exp": now + 300,
        "jti": "review-attestation-000006",
    }
    result["review_attestation"] = {
        "token": _signed_review_token(
            private_key, kid="reviewer-key", claims=claims,
        ),
    }
    decision = evidence.admit_buyer_entity_evidence_packet(
        result, verify_attestation=verifier,
    )
    assert decision["status"] == "HOLD_REVIEW_ATTESTATION_INVALID"


def test_legal_identity_reviewer_role_has_exactly_one_non_operational_permission():
    assert ROLE_PERMISSIONS["legal_identity_reviewer"] == frozenset({
        "buyer_entity_contracting_binding",
    })
    member = TenantMembership(
        tenant_id=TENANT,
        user_id="reviewer:legal-ops-1",
        role="legal_identity_reviewer",
    )
    assert member.can("buyer_entity_contracting_binding") is True
    for permission in ("read", "admin", "manage_members", "operate", "crm:read"):
        assert member.can(permission) is False
    disabled = TenantMembership(
        tenant_id=TENANT,
        user_id="reviewer:legal-ops-1",
        role="legal_identity_reviewer",
        status="disabled",
    )
    assert disabled.can("buyer_entity_contracting_binding") is False


def test_canonical_legal_reviewer_membership_adapter_uses_existing_tenant_reader(monkeypatch):
    reader = object.__new__(EmpireDbCrmMembershipReader)
    memberships = {
        "reviewer:legal-ops-1": TenantMembership(
            tenant_id=TENANT,
            user_id="reviewer:legal-ops-1",
            role="legal_identity_reviewer",
        ),
        "reviewer:revoked": TenantMembership(
            tenant_id=TENANT,
            user_id="reviewer:revoked",
            role="legal_identity_reviewer",
            status="disabled",
        ),
        "reviewer:research": TenantMembership(
            tenant_id=TENANT,
            user_id="reviewer:research",
            role="gtm_research_reviewer",
        ),
        "reviewer:wrong-tenant": TenantMembership(
            tenant_id="00000000-0000-0000-0000-000000000102",
            user_id="reviewer:wrong-tenant",
            role="legal_identity_reviewer",
        ),
    }
    calls = []
    def load(self, subject, tenant_id):
        calls.append((subject, tenant_id))
        return memberships.get(subject)
    monkeypatch.setattr(EmpireDbCrmMembershipReader, "__call__", load)
    authority = evidence.BuyerEntityCanonicalReviewerMembership(
        authoritative_reader=reader,
        expected_tenant=TENANT,
    )
    assert authority("reviewer:legal-ops-1", TENANT) == {
        "reviewer_id": "reviewer:legal-ops-1",
        "active": True,
        "role": "legal_identity_reviewer",
        "scopes": ["buyer_entity_contracting_binding"],
    }
    assert authority("reviewer:revoked", TENANT) is None
    assert authority("reviewer:research", TENANT) is None
    assert authority("reviewer:wrong-tenant", TENANT) is None
    assert authority("", TENANT) is None
    assert calls == [
        ("reviewer:legal-ops-1", TENANT),
        ("reviewer:revoked", TENANT),
        ("reviewer:research", TENANT),
        ("reviewer:wrong-tenant", TENANT),
    ]


def test_legal_reviewer_membership_adapter_rejects_untrusted_reader_and_tenant():
    with pytest.raises(ValueError, match="existing_canonical_membership_reader_required"):
        evidence.BuyerEntityCanonicalReviewerMembership(
            authoritative_reader=object(),
            expected_tenant=TENANT,
        )
    reader = object.__new__(EmpireDbCrmMembershipReader)
    with pytest.raises(evidence.BuyerEntityEvidenceError):
        evidence.BuyerEntityCanonicalReviewerMembership(
            authoritative_reader=reader,
            expected_tenant="not-a-tenant",
        )


def test_held_078_migration_only_adds_dedicated_legal_reviewer_role():
    from pathlib import Path
    sql = (Path(__file__).resolve().parents[1] /
           "migrations/empiredb/078_legal_identity_reviewer_membership_role_held.sql").read_text()
    assert "PREPARED ONLY" in sql
    assert "CRM078_MEMBERSHIP_041_REQUIRED" in sql
    assert "'legal_identity_reviewer'" in sql
    assert "'buyer_entity_contracting_binding'" not in sql
    assert "DROP CONSTRAINT empire_crm_tenant_memberships_role_check" in sql
    assert "SET LOCAL ROLE empiredb_migrator" in sql
    assert "REVOKE" not in sql and "GRANT" not in sql
    for forbidden in ("CREATE ROLE", "ALTER ROLE", "INSERT INTO", "UPDATE ", "DELETE FROM", "PASSWORD"):
        assert forbidden not in sql


def test_signed_reviewer_attestation_is_bound_to_packet_tenant():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    now = 1_798_000_000
    result = packet()
    verifier = evidence.SignedBuyerEntityReviewerVerifier(
        trusted_public_keys={"reviewer-key": public_key},
        reviewer_ids={"reviewer-key": "reviewer:legal-ops-6"},
        load_human_principal=human_principal,
        load_reviewer_authority=lambda reviewer_id, tenant_id: {
            "reviewer_id": reviewer_id,
            "active": True,
            "role": "legal_identity_reviewer",
            "scopes": ["buyer_entity_contracting_binding"],
        } if tenant_id == TENANT else None,
        now=lambda: now,
    )
    claims = {
        "iss": "empire-os",
        "aud": "empire-buyer-entity-review",
        "sub": "reviewer:legal-ops-6",
        "tenant_id": "00000000-0000-0000-0000-000000000102",
        "decision": "APPROVE",
        "scope": "buyer_entity_contracting_binding",
        "packet_sha256": result["packet_sha256"],
        "evidence_collected_by": "intake-operator:buyer-onboarding",
        "iat": now,
        "nbf": now,
        "exp": now + 300,
        "jti": "review-attestation-000007",
    }
    result["review_attestation"] = {
        "token": _signed_review_token(private_key, kid="reviewer-key", claims=claims),
    }
    decision = evidence.admit_buyer_entity_evidence_packet(
        result, verify_attestation=verifier,
    )
    assert decision["status"] == "HOLD_REVIEW_ATTESTATION_INVALID"


def test_distinct_reviewer_account_without_human_principal_evidence_cannot_admit():
    result = packet()
    result["review_attestation"] = {"signature": "opaque"}
    decision = {
        "signature_valid": True,
        "decision": "APPROVE",
        "scope": "buyer_entity_contracting_binding",
        "packet_sha256": result["packet_sha256"],
        "reviewer_id": "reviewer:separate-account",
        "reviewer_authorised": True,
        "reviewer_independent": True,
        "reviewer_account_distinct_from_collector": True,
        "reviewer_human_independence_verified": False,
        "reviewed_at": "2026-12-21T11:00:00+00:00",
        "attestation_id": "attestation:separate-account",
    }
    admitted = evidence.admit_buyer_entity_evidence_packet(
        result,
        verify_attestation=lambda digest, attestation, packet: decision,
    )
    assert admitted["status"] == "HOLD_REVIEW_ATTESTATION_INVALID"


def test_signed_reviewer_and_collector_accounts_mapped_to_same_human_are_rejected():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    now = 1_798_000_000
    result = packet()
    def same_principal(subject, tenant_id):
        return {
            "subject": subject,
            "tenant_id": tenant_id,
            "principal_id_hmac_sha256": evidence.derive_tenant_scoped_human_principal_hmac(
                key=b"fixture-only-key-material-32-bytes!!",
                tenant_id=TENANT,
                principal_id="00000000-0000-0000-0000-000000000999",
            ),
            "evidence_ref": "fixture:same-human:" + subject,
            "verified_at": "2026-01-01T00:00:00+00:00",
            "verified_by": "fixture:identity-verifier",
            "active": True,
        }
    verifier = evidence.SignedBuyerEntityReviewerVerifier(
        trusted_public_keys={"reviewer-key": public_key},
        reviewer_ids={"reviewer-key": "reviewer:legal-ops-7"},
        load_reviewer_authority=lambda reviewer_id, tenant_id: {
            "reviewer_id": reviewer_id,
            "active": True,
            "role": "legal_identity_reviewer",
            "scopes": ["buyer_entity_contracting_binding"],
        },
        load_human_principal=same_principal,
        now=lambda: now,
    )
    claims = {
        "iss": "empire-os",
        "aud": "empire-buyer-entity-review",
        "sub": "reviewer:legal-ops-7",
        "tenant_id": TENANT,
        "decision": "APPROVE",
        "scope": "buyer_entity_contracting_binding",
        "packet_sha256": result["packet_sha256"],
        "evidence_collected_by": "intake-operator:buyer-onboarding",
        "iat": now,
        "nbf": now,
        "exp": now + 300,
        "jti": "review-attestation-000008",
    }
    result["review_attestation"] = {
        "token": _signed_review_token(private_key, kid="reviewer-key", claims=claims),
    }
    decision = evidence.admit_buyer_entity_evidence_packet(
        result, verify_attestation=verifier,
    )
    assert decision["status"] == "HOLD_REVIEW_ATTESTATION_INVALID"


def test_signed_reviewer_verifier_requires_trusted_human_principal_resolver():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    key = Ed25519PrivateKey.generate().public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    with pytest.raises(ValueError, match="trusted human-principal resolver required"):
        evidence.SignedBuyerEntityReviewerVerifier(
            trusted_public_keys={"reviewer-key": key},
            reviewer_ids={"reviewer-key": "reviewer:legal-ops-8"},
            load_reviewer_authority=lambda reviewer_id, tenant_id: None,
        )


def test_human_principal_resolver_must_return_exact_tenant_and_subject():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    now = 1_798_000_000
    result = packet()
    def wrong_tenant_principal(subject, tenant_id):
        record = human_principal(subject, tenant_id)
        record["tenant_id"] = "00000000-0000-0000-0000-000000000102"
        return record
    verifier = evidence.SignedBuyerEntityReviewerVerifier(
        trusted_public_keys={"reviewer-key": public_key},
        reviewer_ids={"reviewer-key": "reviewer:legal-ops-9"},
        load_reviewer_authority=lambda reviewer_id, tenant_id: {
            "reviewer_id": reviewer_id,
            "active": True,
            "role": "legal_identity_reviewer",
            "scopes": ["buyer_entity_contracting_binding"],
        },
        load_human_principal=wrong_tenant_principal,
        now=lambda: now,
    )
    claims = {
        "iss": "empire-os",
        "aud": "empire-buyer-entity-review",
        "sub": "reviewer:legal-ops-9",
        "tenant_id": TENANT,
        "decision": "APPROVE",
        "scope": "buyer_entity_contracting_binding",
        "packet_sha256": result["packet_sha256"],
        "evidence_collected_by": "intake-operator:buyer-onboarding",
        "iat": now,
        "nbf": now,
        "exp": now + 300,
        "jti": "review-attestation-000009",
    }
    result["review_attestation"] = {
        "token": _signed_review_token(private_key, kid="reviewer-key", claims=claims),
    }
    decision = evidence.admit_buyer_entity_evidence_packet(
        result, verify_attestation=verifier,
    )
    assert decision["status"] == "HOLD_REVIEW_ATTESTATION_INVALID"


def test_reviewer_verifier_factory_composes_existing_canonical_readers_without_connecting():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    key = Ed25519PrivateKey.generate().public_key().public_bytes(
        Encoding.Raw, PublicFormat.Raw,
    )
    verifier = evidence.build_buyer_entity_reviewer_verifier(
        trusted_public_keys={"reviewer-key": key},
        reviewer_ids={"reviewer-key": "reviewer:legal-ops-10"},
        membership_dsn="host=localhost dbname=held_fixture user=empire_crm_membership_login",
        expected_tenant=TENANT,
        now=lambda: 1_798_000_000,
    )
    assert isinstance(verifier, evidence.SignedBuyerEntityReviewerVerifier)
    assert isinstance(
        verifier._load_reviewer_authority,
        evidence.BuyerEntityCanonicalReviewerMembership,
    )
    assert isinstance(verifier._load_human_principal, EmpireDbHumanPrincipalReader)


def test_held_079_migration_is_hmac_only_and_creates_no_authority():
    from pathlib import Path
    sql = (Path(__file__).resolve().parents[1] /
           "migrations/empiredb/079_membership_human_principal_reader_held.sql").read_text()
    assert "PREPARED ONLY" in sql
    assert "CRM079_MEMBERSHIP_078_REQUIRED" in sql
    assert "human_principal_hmac_sha256" in sql
    assert "principal_id_hmac_sha256" in sql
    assert "empire_crm_read_human_principal(text,uuid)" in sql
    assert "session_user = 'empire_crm_membership_login'" in sql
    assert "CREATE UNIQUE INDEX empire_crm_active_human_principal_uq" in sql
    assert "REVOKE ALL ON FUNCTION" in sql
    assert "GRANT EXECUTE ON FUNCTION" not in sql
    for forbidden in ("CREATE ROLE", "ALTER ROLE", "INSERT INTO", "UPDATE ", "DELETE FROM", "PASSWORD"):
        assert forbidden not in sql


def test_human_principal_hmac_is_tenant_scoped_and_requires_opaque_uuid():
    key = b"fixture-only-key-material-32-bytes!!"
    principal_id = "00000000-0000-0000-0000-000000000123"
    first = evidence.derive_tenant_scoped_human_principal_hmac(
        key=key, tenant_id=TENANT, principal_id=principal_id,
    )
    repeated = evidence.derive_tenant_scoped_human_principal_hmac(
        key=key, tenant_id=TENANT, principal_id=principal_id,
    )
    other_tenant = evidence.derive_tenant_scoped_human_principal_hmac(
        key=key,
        tenant_id="00000000-0000-0000-0000-000000000102",
        principal_id=principal_id,
    )
    assert first == repeated
    assert first != other_tenant
    assert len(first) == 64
    with pytest.raises(evidence.BuyerEntityEvidenceError, match="minimum_32_bytes"):
        evidence.derive_tenant_scoped_human_principal_hmac(
            key=b"short", tenant_id=TENANT, principal_id=principal_id,
        )
    with pytest.raises(evidence.BuyerEntityEvidenceError, match="canonical_uuid"):
        evidence.derive_tenant_scoped_human_principal_hmac(
            key=key, tenant_id=TENANT, principal_id="person@example.com",
        )
