from __future__ import annotations

import base64
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import uuid

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from empire_os import human_principal_identity as identity


TENANT = "00000000-0000-0000-0000-000000000101"
PRINCIPAL = "00000000-0000-0000-0000-000000000201"
SUBJECT = "reviewer:legal-ops-1"
VERIFIER = "identity-authority:primary"
NOW = 1_798_000_000
HMAC_KEY = b"fixture-human-principal-hmac-key-32-bytes!!"


def _b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _signed_token(private_key, *, claims=None, kid="identity-key"):
    body = claims or {
        "iss": identity.SignedHumanPrincipalEvidenceVerifier.ISSUER,
        "aud": identity.SignedHumanPrincipalEvidenceVerifier.AUDIENCE,
        "sub": SUBJECT,
        "tenant_id": TENANT,
        "principal_id": PRINCIPAL,
        "evidence_ref": "identity-evidence:case-000000000001",
        "verified_at": datetime.fromtimestamp(
            NOW - 3600, timezone.utc
        ).isoformat(),
        "iat": NOW,
        "nbf": NOW,
        "exp": NOW + 240,
        "jti": "identity-assertion-00000001",
    }
    header = {"alg": "EdDSA", "typ": "JWT", "kid": kid}
    first = _b64(json.dumps(header, separators=(",", ":")).encode())
    second = _b64(json.dumps(body, separators=(",", ":")).encode())
    signing_input = (first + "." + second).encode("ascii")
    return first + "." + second + "." + _b64(private_key.sign(signing_input))


def _verifier(private_key, *, tenant=TENANT, now=NOW):
    public = private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    return identity.SignedHumanPrincipalEvidenceVerifier(
        trusted_public_keys={"identity-key": public},
        verifier_ids={"identity-key": VERIFIER},
        expected_tenant=tenant,
        now=lambda: now,
    )


class FakeCursor:
    def __init__(self, rows):
        self.rows = list(rows)
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def execute(self, sql, params=None):
        self.calls.append((sql, params))

    def fetchone(self):
        return self.rows.pop(0) if self.rows else None


class FakeConnection:
    def __init__(self, cursor):
        self._cursor = cursor

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def cursor(self):
        return self._cursor


def test_signed_identity_assertion_verifies_exact_tenant_and_returns_minimal_claims():
    private = Ed25519PrivateKey.generate()
    verifier = _verifier(private)
    token = _signed_token(private)
    result = verifier(token)
    assert result["subject"] == SUBJECT
    assert result["tenant_id"] == TENANT
    assert result["principal_id"] == PRINCIPAL
    assert result["verified_by"] == VERIFIER
    assert result["evidence_ref"] == "identity-evidence:case-000000000001"
    assert len(result["assertion_sha256"]) == 64
    assert "principal_id_hmac_sha256" not in result



def test_identity_assertion_rejects_self_attestation_by_identity_verifier():
    private = Ed25519PrivateKey.generate()
    claims = {
        "iss": identity.SignedHumanPrincipalEvidenceVerifier.ISSUER,
        "aud": identity.SignedHumanPrincipalEvidenceVerifier.AUDIENCE,
        "sub": VERIFIER,
        "tenant_id": TENANT,
        "principal_id": PRINCIPAL,
        "evidence_ref": "identity-evidence:case-000000000001",
        "verified_at": datetime.fromtimestamp(NOW - 3600, timezone.utc).isoformat(),
        "iat": NOW,
        "nbf": NOW,
        "exp": NOW + 240,
        "jti": "identity-assertion-00000002",
    }
    with pytest.raises(identity.HumanPrincipalEvidenceError, match="must_differ_from_verifier"):
        _verifier(private)(_signed_token(private, claims=claims))


def test_identity_assertion_rejects_wrong_tenant_and_untrusted_signer():
    private = Ed25519PrivateKey.generate()
    token = _signed_token(private)
    with pytest.raises(identity.HumanPrincipalEvidenceError, match="tenant_mismatch"):
        _verifier(private, tenant="00000000-0000-0000-0000-000000000102")(token)
    other = Ed25519PrivateKey.generate()
    with pytest.raises(identity.HumanPrincipalEvidenceError, match="signature_invalid"):
        _verifier(other)(token)


@pytest.mark.parametrize("mutation,match", [
    ({"exp": NOW + 1000}, "expired_or_invalid"),
    ({"verified_at": "2026-12-24T00:00:00+00:00"}, "verified_at_future"),
    ({"evidence_ref": "bad evidence ref"}, "evidence_ref_invalid"),
    ({"principal_id": "person@example.com"}, "principal_id_must_be_uuid"),
    ({"jti": "short"}, "jti_invalid"),
])
def test_identity_assertion_rejects_invalid_claims(mutation, match):
    private = Ed25519PrivateKey.generate()
    claims = {
        "iss": identity.SignedHumanPrincipalEvidenceVerifier.ISSUER,
        "aud": identity.SignedHumanPrincipalEvidenceVerifier.AUDIENCE,
        "sub": SUBJECT,
        "tenant_id": TENANT,
        "principal_id": PRINCIPAL,
        "evidence_ref": "identity-evidence:case-000000000001",
        "verified_at": datetime.fromtimestamp(NOW - 3600, timezone.utc).isoformat(),
        "iat": NOW,
        "nbf": NOW,
        "exp": NOW + 240,
        "jti": "identity-assertion-00000001",
    }
    claims.update(mutation)
    with pytest.raises(identity.HumanPrincipalEvidenceError, match=match):
        _verifier(private)(_signed_token(private, claims=claims))


def test_systemd_credential_permissions_reject_group_and_world_access():
    safe = identity._credential_permissions_are_safe(
        0o700, 0o400, delivered_by_systemd=True,
    )
    assert safe is True
    assert identity._credential_permissions_are_safe(
        0o750, 0o400, delivered_by_systemd=True,
    ) is False
    assert identity._credential_permissions_are_safe(
        0o700, 0o440, delivered_by_systemd=True,
    ) is False
    assert identity._credential_permissions_are_safe(
        0o700, 0o404, delivered_by_systemd=True,
    ) is False


def test_writer_constructor_does_not_expose_hmac_loader_injection():
    import inspect

    parameters = inspect.signature(
        identity.EmpireDbHumanPrincipalWriter
    ).parameters
    assert "hmac_key_loader" not in parameters


def test_hmac_key_loader_accepts_only_private_test_credential_file(tmp_path):
    path = tmp_path / "human-principal-hmac.key"
    path.write_bytes(HMAC_KEY)
    os.chmod(tmp_path, 0o700)
    os.chmod(path, 0o400)
    assert identity.load_human_principal_hmac_key(tmp_path) == HMAC_KEY
    os.chmod(path, 0o440)
    with pytest.raises(identity.HumanPrincipalEvidenceError, match="permissions_or_size"):
        identity.load_human_principal_hmac_key(tmp_path)


def test_writer_uses_only_dedicated_session_and_narrow_database_function(monkeypatch):
    private = Ed25519PrivateKey.generate()
    verifier = _verifier(private)
    token = _signed_token(private)
    verified = verifier(token)
    principal_hmac = identity.derive_tenant_scoped_human_principal_hmac(
        key=HMAC_KEY, tenant_id=TENANT, principal_id=PRINCIPAL,
    )
    verified_at = verified["verified_at"]
    receipt_id = "00000000-0000-0000-0000-000000000301"
    cursor = FakeCursor([
        (identity.EmpireDbHumanPrincipalWriter.DATABASE_LOGIN,),
        (
            SUBJECT, TENANT, principal_hmac,
            "identity-evidence:case-000000000001", verified_at,
            VERIFIER, True, receipt_id,
        ),
        None,
    ])
    connection = FakeConnection(cursor)
    monkeypatch.setattr(identity, "load_human_principal_hmac_key", lambda: HMAC_KEY)
    writer = identity.EmpireDbHumanPrincipalWriter(
        dsn="host=fixture dbname=held user=empire_human_principal_writer_login",
        expected_tenant=TENANT,
        verifier=verifier,
        connect_factory=lambda _: connection,
    )
    result = writer.write(token)
    assert result["status"] == "WRITTEN"
    assert result["receipt_id"] == receipt_id
    assert result["principal_id_hmac_sha256"] == principal_hmac
    assert cursor.calls[0][0].startswith("SET LOCAL statement_timeout")
    assert cursor.calls[1][0] == "SELECT session_user"
    assert "empire_crm_write_human_principal" in cursor.calls[2][0]
    assert "UPDATE " not in cursor.calls[2][0].upper()
    assert "INSERT " not in cursor.calls[2][0].upper()
    assert len(cursor.calls[2][1]) == 8


def test_writer_rejects_wrong_database_login_before_loading_key_or_calling_function(monkeypatch):
    private = Ed25519PrivateKey.generate()
    verifier = _verifier(private)
    cursor = FakeCursor([("empire_crm_membership_login",)])
    monkeypatch.setattr(identity, "load_human_principal_hmac_key", lambda: pytest.fail("key must not load for wrong DB login"))
    writer = identity.EmpireDbHumanPrincipalWriter(
        dsn="host=fixture dbname=held user=wrong",
        expected_tenant=TENANT,
        verifier=verifier,
        connect_factory=lambda _: FakeConnection(cursor),
    )
    with pytest.raises(identity.HumanPrincipalEvidenceError, match="database_identity_required"):
        writer.write(_signed_token(private))
    assert len(cursor.calls) == 2
    assert not any("empire_crm_write_human_principal" in call[0] for call in cursor.calls)


def test_writer_rejects_verifier_tenant_mismatch_and_missing_dsn():
    private = Ed25519PrivateKey.generate()
    with pytest.raises(ValueError, match="tenant mismatch"):
        identity.EmpireDbHumanPrincipalWriter(
            dsn="fixture",
            expected_tenant="00000000-0000-0000-0000-000000000102",
            verifier=_verifier(private),
            connect_factory=lambda _: None,
        )
    with pytest.raises(ValueError, match="DSN required"):
        identity.EmpireDbHumanPrincipalWriter(
            dsn="",
            expected_tenant=TENANT,
            verifier=_verifier(private),
            connect_factory=lambda _: None,
        )


def test_writer_sanitises_unavailable_or_unprovisioned_database_function(monkeypatch):
    private = Ed25519PrivateKey.generate()
    cursor = FakeCursor([(identity.EmpireDbHumanPrincipalWriter.DATABASE_LOGIN,)])
    class MissingFunctionCursor(FakeCursor):
        def execute(self, sql, params=None):
            if "empire_crm_write_human_principal" in sql:
                raise RuntimeError("secret DSN must never escape")
            super().execute(sql, params)
    cursor = MissingFunctionCursor([(identity.EmpireDbHumanPrincipalWriter.DATABASE_LOGIN,)])
    monkeypatch.setattr(identity, "load_human_principal_hmac_key", lambda: HMAC_KEY)
    writer = identity.EmpireDbHumanPrincipalWriter(
        dsn="fixture",
        expected_tenant=TENANT,
        verifier=_verifier(private),
        connect_factory=lambda _: FakeConnection(cursor),
    )
    with pytest.raises(identity.HumanPrincipalEvidenceError, match="not_provisioned"):
        writer.write(_signed_token(private))
