"""First-party, opt-in signed tenant-read authentication for Revenue CRM.

Trust: pinned Ed25519 issuer public keys -> strictly validated short-lived
CRM-only bearer claims -> authenticated tenant ID -> existing per-tenant DB
login -> PostgreSQL session_user tenant binding.

No auth is activated by importing this module. Token minting belongs to the
independently authenticated EmpireOS login/issuer, never a public CRM endpoint.
"""
from __future__ import annotations

import base64
import binascii
import json
from datetime import datetime, timezone
import re
import time
from dataclasses import dataclass
from collections.abc import Callable, Mapping
from typing import Any
from uuid import UUID

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi import Request

from empire_os.saas_scale import TenantMembership

MAX_TOKEN_BYTES = 4096
MAX_LIFETIME_SECONDS = 900
ALLOWED_CLOCK_SKEW_SECONDS = 30
AUTHORIZATION_AUDIENCE = "empire-revenue-crm"
AUTHORIZATION_SCOPE = "crm:read"
AUTHORIZATION_ISSUER = "empire-os"
_KEY_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_SUBJECT = re.compile(r"^[A-Za-z0-9:@._/-]{1,128}$")
_JTI = re.compile(r"^[A-Za-z0-9_-]{16,128}$")


def _no_duplicate_properties(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate signed-token property")
        result[key] = value
    return result


def _decode(encoded: str, maximum: int) -> bytes:
    if not isinstance(encoded, str) or not encoded or "=" in encoded:
        raise ValueError("invalid token segment")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", encoded):
        raise ValueError("invalid token alphabet")
    if len(encoded) > maximum * 2:
        raise ValueError("oversized token segment")
    try:
        raw = base64.b64decode(
            encoded + ("=" * (-len(encoded) % 4)),
            altchars=b"-_", validate=True,
        )
    except (binascii.Error, ValueError) as exc:
        raise ValueError("invalid token encoding") from exc
    if len(raw) > maximum:
        raise ValueError("oversized token segment")
    if base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii") != encoded:
        raise ValueError("noncanonical token encoding")
    return raw


def _object(segment: str, maximum: int) -> dict[str, Any]:
    raw = _decode(segment, maximum)
    try:
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_no_duplicate_properties,
            parse_constant=lambda _: (_ for _ in ()).throw(ValueError("invalid constant")),
        )
    except (UnicodeError, json.JSONDecodeError, ValueError) as exc:
        raise ValueError("invalid token JSON") from exc
    if not isinstance(value, dict):
        raise ValueError("signed token object required")
    return value


@dataclass(frozen=True)
class VerifiedCrmPrincipal:
    subject: str
    tenant_id: str
    membership: TenantMembership


class SignedCrmTenantVerifier:
    """Pinned-key JWT EdDSA verifier: never accepts caller-supplied keys."""

    def __init__(
        self, public_keys: Mapping[str, bytes | Ed25519PublicKey],
        *,
        load_membership: Callable[[str, str], TenantMembership | None],
        now: Callable[[], int] | None = None,
    ) -> None:
        if not callable(load_membership):
            raise ValueError("trusted CRM membership lookup required")
        if not public_keys:
            raise ValueError("trusted CRM signing public keys required")
        keys: dict[str, Ed25519PublicKey] = {}
        for key_id, key_material in public_keys.items():
            if not isinstance(key_id, str) or not _KEY_ID.fullmatch(key_id):
                raise ValueError("invalid trusted CRM key ID")
            if isinstance(key_material, Ed25519PublicKey):
                key = key_material
            elif isinstance(key_material, bytes) and len(key_material) == 32:
                key = Ed25519PublicKey.from_public_bytes(key_material)
            else:
                raise ValueError("invalid trusted CRM Ed25519 key")
            keys[key_id] = key
        self._public_keys = keys
        self._load_membership = load_membership
        self._now = now or (lambda: int(time.time()))

    def authenticate(self, token: str) -> str:
        """Preserve the existing tenant-only reader interface."""
        return self.authenticate_principal(token).tenant_id

    def authenticate_principal(self, token: str) -> VerifiedCrmPrincipal:
        if not isinstance(token, str) or len(token) > MAX_TOKEN_BYTES:
            raise ValueError("invalid CRM bearer")
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("malformed CRM bearer")
        header = _object(parts[0], 384)
        if set(header) != {"alg", "typ", "kid"}:
            raise ValueError("unexpected CRM JWT headers")
        if header["alg"] != "EdDSA" or header["typ"] != "JWT":
            raise ValueError("unsupported CRM JWT algorithm")
        key_id = header["kid"]
        if not isinstance(key_id, str) or not _KEY_ID.fullmatch(key_id):
            raise ValueError("invalid CRM signing key")
        key = self._public_keys.get(key_id)
        if key is None:
            raise ValueError("untrusted CRM signing key")
        signature = _decode(parts[2], 64)
        if len(signature) != 64:
            raise ValueError("invalid CRM signature length")
        try:
            key.verify(signature, (parts[0] + "." + parts[1]).encode("ascii"))
        except InvalidSignature as exc:
            raise ValueError("invalid CRM signature") from exc

        claims = _object(parts[1], 1536)
        if set(claims) != {
            "iss", "aud", "sub", "tenant_id", "scope", "iat", "nbf", "exp", "jti",
        }:
            raise ValueError("unexpected CRM identity claims")
        if (
            claims["iss"] != AUTHORIZATION_ISSUER
            or claims["aud"] != AUTHORIZATION_AUDIENCE
            or claims["scope"] != AUTHORIZATION_SCOPE
        ):
            raise ValueError("CRM issuer, audience or scope mismatch")
        if not isinstance(claims["sub"], str) or not _SUBJECT.fullmatch(claims["sub"]):
            raise ValueError("verified CRM subject required")
        if not isinstance(claims["jti"], str) or not _JTI.fullmatch(claims["jti"]):
            raise ValueError("valid CRM token ID required")
        iat, nbf, exp = (claims[name] for name in ("iat", "nbf", "exp"))
        if any(type(v) is not int for v in (iat, nbf, exp)):
            raise ValueError("integer CRM token timestamps required")
        now = int(self._now())
        if (
            exp <= iat or exp - iat > MAX_LIFETIME_SECONDS
            or iat > now + ALLOWED_CLOCK_SKEW_SECONDS
            or nbf > now + ALLOWED_CLOCK_SKEW_SECONDS
            or exp <= now - ALLOWED_CLOCK_SKEW_SECONDS
            or nbf > exp
        ):
            raise ValueError("expired or invalid CRM bearer lifetime")
        try:
            tenant = str(UUID(str(claims["tenant_id"])))
        except (TypeError, ValueError, AttributeError) as exc:
            raise ValueError("invalid signed CRM tenant ID") from exc
        if tenant != claims["tenant_id"]:
            raise ValueError("noncanonical signed CRM tenant ID")

        # Cryptographic validity alone is NOT active user/tenant authority.
        # Require a fresh authoritative membership read on every request;
        # no caller-provided membership objects, booleans or bearer claims.
        try:
            membership = self._load_membership(claims["sub"], tenant)
            permitted = (
                isinstance(membership, TenantMembership)
                and membership.user_id == claims["sub"]
                and membership.tenant_id == tenant
                and membership.can("read")
            )
        except Exception:
            permitted = False
        if not permitted:
            raise ValueError("active canonical CRM membership required")
        return VerifiedCrmPrincipal(claims["sub"], tenant, membership)


class EmpireDbCrmMembershipReader:
    """Dedicated, least-privilege EmpireDB membership lookup for signed CRM.

    This does not authenticate a human. Only a separately authenticated issuer
    may sign CRM user tokens. The same bounded reader also returns the two
    isolated reviewer-only roles to their purpose-specific adapters; the CRM
    token verifier still requires the read permission, so reviewer roles cannot
    log in to CRM. The dedicated LOGIN cannot select membership-table rows.
    """

    DATABASE_LOGIN = "empire_crm_membership_login"
    SQL = (
        "SELECT user_id, tenant_id, role, status "
        "FROM public.empire_crm_read_member(%s::text,%s::uuid)"
    )

    def __init__(
        self,
        dsn: str,
        *,
        connect_factory: Callable | None = None,
    ) -> None:
        self._dsn = str(dsn or "").strip()
        if not self._dsn:
            raise ValueError("dedicated membership lookup database connection required")
        if connect_factory is None:
            import psycopg
            connect_factory = psycopg.connect
        self._connect = connect_factory

    def __call__(self, user_id: str, tenant_id: str) -> TenantMembership | None:
        if not isinstance(user_id, str) or not _SUBJECT.fullmatch(user_id):
            return None
        try:
            expected = str(UUID(str(tenant_id)))
        except (TypeError, ValueError, AttributeError):
            return None
        if expected != tenant_id:
            return None

        try:
            with self._connect(self._dsn) as connection:
                with connection.cursor() as cursor:
                    cursor.execute("SET TRANSACTION READ ONLY")
                    cursor.execute("SET LOCAL statement_timeout = '3000ms'")
                    cursor.execute("SELECT session_user")
                    identity = cursor.fetchone()
                    if (
                        not isinstance(identity, (list, tuple))
                        or len(identity) != 1
                        or identity[0] != self.DATABASE_LOGIN
                    ):
                        return None
                    cursor.execute(self.SQL, (user_id, expected))
                    row = cursor.fetchone()
                    if row is None or len(row) != 4:
                        return None
                    membership = TenantMembership(
                        user_id=str(row[0]), tenant_id=str(row[1]),
                        role=str(row[2]), status=str(row[3]),
                    )
                    membership.validate()
                    if (
                        membership.user_id != user_id
                        or membership.tenant_id != expected
                        or not (
                            membership.can("read")
                            # Allow the SAME existing protected membership
                            # reader to return a GTM-only reviewer role.
                            # SignedCrmTenantVerifier separately still
                            # requires can("read"), so a reviewer cannot
                            # log into CRM or inherit customer read grants.
                            or (
                                membership.role == "gtm_research_reviewer"
                                and membership.can(
                                    "gtm:independent-research-review"
                                )
                            )
                            # Legal identity review is also a distinct,
                            # non-CRM permission. SignedCrmTenantVerifier
                            # continues to require read independently.
                            or (
                                membership.role == "legal_identity_reviewer"
                                and membership.can(
                                    "buyer_entity_contracting_binding"
                                )
                            )
                        )
                    ):
                        return None
                    # Malformed/ambiguous SQL function results fail closed.
                    if cursor.fetchone() is not None:
                        return None
                    return membership
        except Exception:
            # Driver diagnostics can include credentials; never expose them.
            return None



class EmpireDbHumanPrincipalReader:
    """Read one verified human-principal binding through the existing membership LOGIN.

    This does not authenticate a person or create identity evidence. It only
    returns an already verified HMAC/evidence reference for an exact subject
    and pinned tenant. The function grant and underlying records remain
    separately provisioned; no direct membership-table access is granted.
    """

    DATABASE_LOGIN = EmpireDbCrmMembershipReader.DATABASE_LOGIN
    SQL = (
        "SELECT subject, tenant_id, principal_id_hmac_sha256, evidence_ref, "
        "verified_at, verified_by, active "
        "FROM public.empire_crm_read_human_principal(%s::text,%s::uuid)"
    )

    def __init__(
        self,
        dsn: str,
        *,
        expected_tenant: str,
        connect_factory: Callable | None = None,
    ) -> None:
        self._dsn = str(dsn or "").strip()
        if not self._dsn:
            raise ValueError("dedicated human-principal lookup database connection required")
        try:
            tenant = str(UUID(str(expected_tenant)))
        except (TypeError, ValueError, AttributeError) as exc:
            raise ValueError("canonical human-principal tenant required") from exc
        if tenant != expected_tenant:
            raise ValueError("canonical human-principal tenant required")
        if connect_factory is None:
            import psycopg
            connect_factory = psycopg.connect
        self._connect = connect_factory
        self._tenant = tenant

    def __call__(self, subject: str, tenant_id: str) -> Mapping[str, Any] | None:
        if (
            not isinstance(subject, str) or not _SUBJECT.fullmatch(subject)
            or tenant_id != self._tenant
        ):
            return None
        try:
            with self._connect(self._dsn) as connection:
                with connection.cursor() as cursor:
                    cursor.execute("SET TRANSACTION READ ONLY")
                    cursor.execute("SET LOCAL statement_timeout = '3000ms'")
                    cursor.execute("SELECT session_user")
                    identity = cursor.fetchone()
                    if (
                        not isinstance(identity, (list, tuple))
                        or len(identity) != 1
                        or identity[0] != self.DATABASE_LOGIN
                    ):
                        return None
                    cursor.execute(self.SQL, (subject, self._tenant))
                    row = cursor.fetchone()
                    if row is None or len(row) != 7 or cursor.fetchone() is not None:
                        return None
                    verified_at = row[4]
                    if (
                        row[0] != subject
                        or str(row[1]) != self._tenant
                        or not isinstance(row[2], str)
                        or re.fullmatch(r"[a-f0-9]{64}", row[2]) is None
                        or not isinstance(row[3], str)
                        or not row[3].strip()
                        or len(row[3]) > 1024
                        or not isinstance(verified_at, datetime)
                        or verified_at.tzinfo is None
                        or verified_at.utcoffset() is None
                        or verified_at > datetime.now(timezone.utc)
                        or not isinstance(row[5], str)
                        or not _SUBJECT.fullmatch(row[5])
                        or row[5] == subject
                        or row[6] is not True
                    ):
                        return None
                    return {
                        "subject": subject,
                        "tenant_id": self._tenant,
                        "principal_id_hmac_sha256": row[2],
                        "evidence_ref": row[3].strip(),
                        "verified_at": verified_at.astimezone(timezone.utc).isoformat(),
                        "verified_by": row[5],
                        "active": True,
                    }
        except Exception:
            # Driver diagnostics can contain credentials; never expose them.
            return None


def build_signed_crm_tenant_authenticator(
    trusted_public_keys: Mapping[str, bytes | Ed25519PublicKey],
    *,
    load_membership: Callable[[str, str], TenantMembership | None],
    now: Callable[[], int] | None = None,
) -> Callable[[Request], str | None]:
    """Opt-in verified bearer hook; caller must provide authoritative membership.

    The lookup must query a trusted up-to-date identity store keyed by both
    signed user and signed tenant. It must never trust request-provided roles.
    If no such store exists in the live runtime, do not mount this hook.
    """
    verifier = SignedCrmTenantVerifier(
        trusted_public_keys, load_membership=load_membership, now=now,
    )

    def authenticate_tenant(request: Request) -> str | None:
        headers = request.headers.getlist("authorization")
        if len(headers) != 1:
            return None
        authorization = headers[0]
        if not authorization.startswith("Bearer "):
            return None
        token = authorization[len("Bearer "):]
        if not token or token != token.strip() or " " in token:
            return None
        try:
            return verifier.authenticate(token)
        except ValueError:
            # Invalid identity is unauthenticated (401 at the CRM router).
            return None

    return authenticate_tenant
