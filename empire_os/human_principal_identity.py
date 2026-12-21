"""Source-only trusted human-principal evidence writer.

The writer accepts only short-lived Ed25519 assertions from a pinned
first-party identity authority. It derives a tenant-scoped HMAC and calls one
narrow database function. It never writes membership tables directly.

Production use is deliberately unavailable until a separate, approved
migration defines the function and a dedicated LOGIN receives EXECUTE.
No key, DSN, identity record, grant, migration or service unit is provisioned
by importing or constructing these classes.
"""
from __future__ import annotations

import base64
import binascii
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import time
from typing import Any, Callable, Mapping
from uuid import UUID

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from empire_os.buyer_entity_evidence import (
    BuyerEntityEvidenceError,
    derive_tenant_scoped_human_principal_hmac,
)


class HumanPrincipalEvidenceError(ValueError):
    """Trusted human-principal assertion or persistence contract is invalid."""


_SUBJECT = re.compile(r"^[A-Za-z0-9:@._/-]{1,128}$")
_KEY_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_JTI = re.compile(r"^[A-Za-z0-9_-]{16,128}$")
_EVIDENCE_REF = re.compile(r"^[A-Za-z0-9:/._-]{1,1024}$")
_HEX_SHA256 = re.compile(r"^[a-f0-9]{64}$")


def _canonical_uuid(value: Any, field: str) -> str:
    try:
        result = str(UUID(str(value or "")))
    except (TypeError, ValueError, AttributeError) as exc:
        raise HumanPrincipalEvidenceError(field + "_must_be_uuid") from exc
    if result != value:
        raise HumanPrincipalEvidenceError(field + "_must_be_canonical_uuid")
    return result


def _decode_segment(segment: str, maximum: int) -> bytes:
    if (
        not isinstance(segment, str) or not segment or "=" in segment
        or not re.fullmatch(r"[A-Za-z0-9_-]+", segment)
        or len(segment) > maximum * 2
    ):
        raise HumanPrincipalEvidenceError("identity_assertion_segment_invalid")
    try:
        raw = base64.b64decode(
            segment + ("=" * (-len(segment) % 4)),
            altchars=b"-_", validate=True,
        )
    except (binascii.Error, ValueError) as exc:
        raise HumanPrincipalEvidenceError("identity_assertion_encoding_invalid") from exc
    if (
        len(raw) > maximum
        or base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii") != segment
    ):
        raise HumanPrincipalEvidenceError("identity_assertion_segment_noncanonical")
    return raw


def _json_object(raw: bytes) -> dict[str, Any]:
    def no_duplicates(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise HumanPrincipalEvidenceError("identity_assertion_duplicate_claim")
            result[key] = value
        return result

    try:
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=no_duplicates,
            parse_constant=lambda _: (_ for _ in ()).throw(
                HumanPrincipalEvidenceError("identity_assertion_constant_invalid")
            ),
        )
    except (UnicodeError, ValueError, TypeError) as exc:
        if isinstance(exc, HumanPrincipalEvidenceError):
            raise
        raise HumanPrincipalEvidenceError("identity_assertion_json_invalid") from exc
    if not isinstance(value, dict):
        raise HumanPrincipalEvidenceError("identity_assertion_object_required")
    return value


def _credential_permissions_are_safe(
    directory_mode: int,
    file_mode: int,
    *,
    delivered_by_systemd: bool,
) -> bool:
    if delivered_by_systemd:
        return not (
            file_mode & 0o077
            or file_mode & 0o222
            or directory_mode & 0o077
        )
    return not (
        file_mode & 0o077
        or file_mode & 0o222
        or directory_mode & 0o077
    )


def load_human_principal_hmac_key(
    credential_directory: str | Path | None = None,
) -> bytes:
    """Load only the future writer unit's systemd-delivered HMAC key.

    An explicit directory is retained solely for isolated tests. Production
    calls must use the exact CREDENTIALS_DIRECTORY of the named unit.
    """
    expected_directory = Path(
        "/run/credentials/empire-human-principal-write.service"
    )
    if credential_directory is None:
        raw = os.environ.get("CREDENTIALS_DIRECTORY")
        if raw != str(expected_directory):
            raise HumanPrincipalEvidenceError(
                "human_principal_systemd_credential_context_required"
            )
        directory = expected_directory
        delivered_by_systemd = True
    else:
        directory = Path(credential_directory)
        delivered_by_systemd = (
            os.environ.get("CREDENTIALS_DIRECTORY") == str(expected_directory)
            and directory == expected_directory
        )
    if directory.is_symlink() or not directory.is_dir():
        raise HumanPrincipalEvidenceError("human_principal_credential_directory_invalid")
    path = directory / "human-principal-hmac.key"
    if path.is_symlink() or not path.is_file():
        raise HumanPrincipalEvidenceError("human_principal_hmac_key_missing")
    stat = path.stat()
    directory_mode = directory.stat().st_mode & 0o777
    file_mode = stat.st_mode & 0o777
    if not _credential_permissions_are_safe(
        directory_mode, file_mode, delivered_by_systemd=delivered_by_systemd
    ) or not 32 <= stat.st_size <= 128:
        raise HumanPrincipalEvidenceError("human_principal_hmac_key_permissions_or_size_invalid")
    try:
        key = path.read_bytes()
    except OSError:
        raise HumanPrincipalEvidenceError("human_principal_hmac_key_unreadable") from None
    if len(key) != stat.st_size or not 32 <= len(key) <= 128:
        raise HumanPrincipalEvidenceError("human_principal_hmac_key_size_invalid")
    return key


class SignedHumanPrincipalEvidenceVerifier:
    """Verify a first-party identity assertion against pinned Ed25519 keys."""

    ISSUER = "empire-first-party-identity"
    AUDIENCE = "empire-human-principal-binding"
    MAX_TOKEN_BYTES = 4096
    MAX_LIFETIME_SECONDS = 300
    CLOCK_SKEW_SECONDS = 30
    MAX_EVIDENCE_AGE_SECONDS = 30 * 86400

    def __init__(
        self,
        *,
        trusted_public_keys: Mapping[str, bytes | Ed25519PublicKey],
        verifier_ids: Mapping[str, str],
        expected_tenant: str,
        now: Callable[[], int] | None = None,
    ) -> None:
        if not trusted_public_keys or set(trusted_public_keys) != set(verifier_ids):
            raise ValueError("pinned first-party identity keys and verifier IDs required")
        tenant = _canonical_uuid(expected_tenant, "expected_tenant")
        self._tenant = tenant
        self._keys: dict[str, Ed25519PublicKey] = {}
        self._verifiers: dict[str, str] = {}
        for key_id, material in trusted_public_keys.items():
            if not isinstance(key_id, str) or not _KEY_ID.fullmatch(key_id):
                raise ValueError("invalid first-party identity key ID")
            verifier_id = verifier_ids[key_id]
            if not isinstance(verifier_id, str) or not _SUBJECT.fullmatch(verifier_id):
                raise ValueError("invalid first-party identity verifier ID")
            if isinstance(material, Ed25519PublicKey):
                public_key = material
            elif isinstance(material, bytes) and len(material) == 32:
                public_key = Ed25519PublicKey.from_public_bytes(material)
            else:
                raise ValueError("invalid first-party identity Ed25519 public key")
            self._keys[key_id] = public_key
            self._verifiers[key_id] = verifier_id
        self._now = now or (lambda: int(time.time()))

    @staticmethod
    def _timestamp(value: Any) -> datetime:
        if not isinstance(value, str) or not value.strip():
            raise HumanPrincipalEvidenceError("identity_evidence_timestamp_required")
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except (TypeError, ValueError, OverflowError) as exc:
            raise HumanPrincipalEvidenceError("identity_evidence_timestamp_invalid") from exc
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise HumanPrincipalEvidenceError("identity_evidence_timestamp_must_be_aware")
        return parsed.astimezone(timezone.utc)

    def __call__(self, token: str) -> dict[str, Any]:
        if not isinstance(token, str) or len(token) > self.MAX_TOKEN_BYTES:
            raise HumanPrincipalEvidenceError("identity_assertion_token_invalid")
        parts = token.split(".")
        if len(parts) != 3:
            raise HumanPrincipalEvidenceError("identity_assertion_token_malformed")
        header = _json_object(_decode_segment(parts[0], 384))
        if set(header) != {"alg", "typ", "kid"}:
            raise HumanPrincipalEvidenceError("identity_assertion_header_invalid")
        if header.get("alg") != "EdDSA" or header.get("typ") != "JWT":
            raise HumanPrincipalEvidenceError("identity_assertion_algorithm_invalid")
        key_id = header.get("kid")
        if not isinstance(key_id, str) or key_id not in self._keys:
            raise HumanPrincipalEvidenceError("identity_assertion_key_untrusted")
        signature = _decode_segment(parts[2], 64)
        if len(signature) != 64:
            raise HumanPrincipalEvidenceError("identity_assertion_signature_invalid")
        try:
            self._keys[key_id].verify(
                signature, (parts[0] + "." + parts[1]).encode("ascii")
            )
        except (InvalidSignature, ValueError) as exc:
            raise HumanPrincipalEvidenceError("identity_assertion_signature_invalid") from exc

        claims = _json_object(_decode_segment(parts[1], 2048))
        required = {
            "iss", "aud", "sub", "tenant_id", "principal_id",
            "evidence_ref", "verified_at", "iat", "nbf", "exp", "jti",
        }
        if set(claims) != required:
            raise HumanPrincipalEvidenceError("identity_assertion_claim_set_invalid")
        if claims["iss"] != self.ISSUER or claims["aud"] != self.AUDIENCE:
            raise HumanPrincipalEvidenceError("identity_assertion_issuer_or_audience_invalid")
        subject = claims["sub"]
        if not isinstance(subject, str) or not _SUBJECT.fullmatch(subject):
            raise HumanPrincipalEvidenceError("identity_assertion_subject_invalid")
        if claims["tenant_id"] != self._tenant:
            raise HumanPrincipalEvidenceError("identity_assertion_tenant_mismatch")
        principal_id = _canonical_uuid(claims["principal_id"], "principal_id")
        if subject == self._verifiers[key_id]:
            raise HumanPrincipalEvidenceError("identity_subject_must_differ_from_verifier")
        evidence_ref = claims["evidence_ref"]
        if not isinstance(evidence_ref, str) or not _EVIDENCE_REF.fullmatch(evidence_ref):
            raise HumanPrincipalEvidenceError("identity_assertion_evidence_ref_invalid")
        verified_at = self._timestamp(claims["verified_at"])
        now = int(self._now())
        verified_epoch = int(verified_at.timestamp())
        if verified_epoch > now + self.CLOCK_SKEW_SECONDS:
            raise HumanPrincipalEvidenceError("identity_assertion_verified_at_future")
        if now - verified_epoch > self.MAX_EVIDENCE_AGE_SECONDS:
            raise HumanPrincipalEvidenceError("identity_assertion_evidence_stale")
        jti = claims["jti"]
        if not isinstance(jti, str) or not _JTI.fullmatch(jti):
            raise HumanPrincipalEvidenceError("identity_assertion_jti_invalid")
        timestamps = (claims["iat"], claims["nbf"], claims["exp"])
        if any(type(value) is not int for value in timestamps):
            raise HumanPrincipalEvidenceError("identity_assertion_integer_timestamps_required")
        issued, not_before, expires = timestamps
        if (
            expires <= issued
            or expires - issued > self.MAX_LIFETIME_SECONDS
            or issued > now + self.CLOCK_SKEW_SECONDS
            or not_before > now + self.CLOCK_SKEW_SECONDS
            or expires <= now - self.CLOCK_SKEW_SECONDS
            or not_before > expires
        ):
            raise HumanPrincipalEvidenceError("identity_assertion_expired_or_invalid")
        return {
            "subject": subject,
            "tenant_id": self._tenant,
            "principal_id": principal_id,
            "evidence_ref": evidence_ref,
            "verified_at": verified_at,
            "verified_by": self._verifiers[key_id],
            "jti": jti,
            "assertion_sha256": hashlib.sha256(token.encode("ascii")).hexdigest(),
        }


class EmpireDbHumanPrincipalWriter:
    """Write one verified principal through a future narrow database function.

    No direct table DML is issued. The database function, dedicated LOGIN and
    EXECUTE grant are deliberately NOT included in this source-only change.
    """

    DATABASE_LOGIN = "empire_human_principal_writer_login"
    SQL = (
        "SELECT subject, tenant_id, principal_id_hmac_sha256, evidence_ref, "
        "verified_at, verified_by, active, receipt_id "
        "FROM public.empire_crm_write_human_principal("
        "%s::text,%s::uuid,%s::text,%s::text,%s::timestamptz,"
        "%s::text,%s::text,%s::text)"
    )

    def __init__(
        self,
        *,
        dsn: str,
        expected_tenant: str,
        verifier: SignedHumanPrincipalEvidenceVerifier,
        connect_factory: Callable | None = None,
    ) -> None:
        self._dsn = str(dsn or "").strip()
        if not self._dsn:
            raise ValueError("dedicated human-principal writer DSN required")
        tenant = _canonical_uuid(expected_tenant, "writer_tenant")
        if tenant != expected_tenant or type(verifier) is not SignedHumanPrincipalEvidenceVerifier:
            raise ValueError("pinned tenant and identity assertion verifier required")
        if verifier._tenant != tenant:
            raise ValueError("writer and identity verifier tenant mismatch")
        if connect_factory is None:
            import psycopg
            connect_factory = psycopg.connect
        self._tenant = tenant
        self._verifier = verifier
        # Do not expose key-loader injection through the production constructor.
        # Tests may patch the module-owned loader at the trusted module boundary.
        self._load_key = load_human_principal_hmac_key
        self._connect = connect_factory

    def write(self, token: str) -> dict[str, Any]:
        """Persist one signed identity assertion; DB-side JTI replay control is required."""
        evidence = self._verifier(token)
        if evidence["tenant_id"] != self._tenant:
            raise HumanPrincipalEvidenceError("writer_tenant_mismatch")
        try:
            with self._connect(self._dsn) as connection:
                with connection.cursor() as cursor:
                    cursor.execute("SET LOCAL statement_timeout = '3000ms'")
                    cursor.execute("SELECT session_user")
                    identity = cursor.fetchone()
                    if (
                        not isinstance(identity, (list, tuple))
                        or len(identity) != 1
                        or identity[0] != self.DATABASE_LOGIN
                    ):
                        raise HumanPrincipalEvidenceError(
                            "dedicated_writer_database_identity_required"
                        )
                    # Only load the HMAC key after the dedicated DB identity is proven.
                    try:
                        key = self._load_key()
                        if not isinstance(key, bytes) or len(key) < 32:
                            raise HumanPrincipalEvidenceError(
                                "human_principal_hmac_key_invalid"
                            )
                        principal_hmac = derive_tenant_scoped_human_principal_hmac(
                            key=key,
                            tenant_id=self._tenant,
                            principal_id=evidence["principal_id"],
                        )
                    except (OSError, BuyerEntityEvidenceError, HumanPrincipalEvidenceError):
                        raise HumanPrincipalEvidenceError(
                            "human_principal_key_or_derivation_unavailable"
                        ) from None
                    finally:
                        # Python cannot guarantee zeroisation of immutable bytes.
                        key = None

                    params = (
                        evidence["subject"],
                        self._tenant,
                        principal_hmac,
                        evidence["evidence_ref"],
                        evidence["verified_at"],
                        evidence["verified_by"],
                        evidence["jti"],
                        evidence["assertion_sha256"],
                    )
                    cursor.execute(self.SQL, params)
                    row = cursor.fetchone()
                    if row is None or len(row) != 8 or cursor.fetchone() is not None:
                        raise HumanPrincipalEvidenceError(
                            "human_principal_write_receipt_invalid"
                        )
                    if (
                        row[0] != evidence["subject"]
                        or str(row[1]) != self._tenant
                        or row[2] != principal_hmac
                        or row[3] != evidence["evidence_ref"]
                        or row[4] != evidence["verified_at"]
                        or row[5] != evidence["verified_by"]
                        or row[6] is not True
                        or not isinstance(row[4], datetime)
                        or row[4].tzinfo is None
                        or row[4].utcoffset() is None
                    ):
                        raise HumanPrincipalEvidenceError(
                            "human_principal_write_receipt_mismatch"
                        )
                    try:
                        receipt_id = str(UUID(str(row[7])))
                    except (TypeError, ValueError, AttributeError):
                        raise HumanPrincipalEvidenceError(
                            "human_principal_write_receipt_id_invalid"
                        ) from None
                    if receipt_id != str(row[7]):
                        raise HumanPrincipalEvidenceError(
                            "human_principal_write_receipt_id_noncanonical"
                        )
                    return {
                        "status": "WRITTEN",
                        "subject": row[0],
                        "tenant_id": self._tenant,
                        "principal_id_hmac_sha256": row[2],
                        "evidence_ref": row[3],
                        "verified_at": row[4].astimezone(timezone.utc).isoformat(),
                        "verified_by": row[5],
                        "active": True,
                        "receipt_id": receipt_id,
                        "assertion_sha256": evidence["assertion_sha256"],
                        "database_function_contract": "empire_crm_write_human_principal_v1",
                    }
        except HumanPrincipalEvidenceError:
            raise
        except Exception:
            # Database diagnostics can disclose DSNs or credentials.
            raise HumanPrincipalEvidenceError(
                "human_principal_writer_unavailable_or_not_provisioned"
            ) from None
