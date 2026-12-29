"""Authentik + canonical EmpireDB membership authentication for ATHENA generation.

The tenant header is a selector only, never authority. A verified Authentik
access token supplies the subject; the existing canonical EmpireDB membership
reader must independently confirm that exact subject/tenant pair on every
request. WARDEN remains responsible for action-specific permission.

No membership table, DB role, credential, tenant, or grant is created here.
The canonical CRM membership migration/reader must be separately activated.
"""
from __future__ import annotations

import os
import re
from typing import Any, Callable, Mapping
from urllib.parse import urlsplit
from uuid import UUID

import jwt
from jwt import InvalidTokenError, PyJWKClient, PyJWKClientError
from starlette.requests import Request

from empire_os.saas_scale import TenantMembership


class AthenaGenerationIdentityUnavailable(RuntimeError):
    """The identity authority or canonical membership reader is unavailable."""


class AuthentikAthenaGenerationAuthenticator:
    """Authenticate one Authentik subject and prove its active tenant membership."""

    ALGORITHM = "RS256"
    MAX_TOKEN_BYTES = 16_384
    MAX_TOKEN_LIFETIME_SECONDS = 900
    CLOCK_SKEW_SECONDS = 30
    REQUIRED_SCOPE = "athena:generation:request"
    SUBJECT_PATTERN = re.compile(r"^[A-Za-z0-9:@._/-]{1,128}$")

    def __init__(
        self,
        *,
        issuer: str,
        audience: str,
        jwks_uri: str,
        membership_reader: Callable[[str, str], TenantMembership | None],
        signing_key_resolver: Callable[[str], Any] | None = None,
    ) -> None:
        self._issuer = self._https_url(issuer, "issuer")
        self._audience = str(audience or "").strip()
        if not self._audience or len(self._audience) > 256:
            raise ValueError("athena_generation_authentik_audience_invalid")
        self._jwks_uri = self._https_url(jwks_uri, "jwks_uri")
        if urlsplit(self._issuer).netloc.lower() != urlsplit(self._jwks_uri).netloc.lower():
            raise ValueError("athena_generation_jwks_origin_mismatch")
        if not callable(membership_reader):
            raise ValueError("canonical_empiredb_membership_reader_required")
        self._membership_reader = membership_reader
        self._resolve_key = signing_key_resolver or PyJWKClient(
            self._jwks_uri, cache_jwk_set=True, lifespan=300, timeout=3,
        ).get_signing_key_from_jwt

    @staticmethod
    def _https_url(value: str, field: str) -> str:
        parsed = urlsplit(str(value or "").strip())
        if (
            parsed.scheme != "https" or not parsed.hostname
            or parsed.username is not None or parsed.password is not None
            or parsed.query or parsed.fragment
        ):
            raise ValueError("athena_generation_" + field + "_must_be_https_url")
        return parsed.geturl()

    @staticmethod
    def _single_header(request: Request, name: str) -> str | None:
        values = request.headers.getlist(name)
        if len(values) != 1:
            return None
        value = values[0]
        return value if isinstance(value, str) and value == value.strip() and value else None

    def __call__(self, request: Request) -> Mapping[str, str]:
        authorization = self._single_header(request, "authorization")
        tenant_value = self._single_header(request, "x-empire-tenant-id")
        if authorization is None or tenant_value is None:
            raise ValueError("athena_generation_bearer_and_tenant_selector_required")
        parts = authorization.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            raise ValueError("athena_generation_bearer_invalid")
        token = parts[1]
        if not token or len(token.encode("utf-8")) > self.MAX_TOKEN_BYTES:
            raise ValueError("athena_generation_bearer_invalid")

        try:
            tenant_id = str(UUID(tenant_value))
        except (TypeError, ValueError, AttributeError) as exc:
            raise ValueError("athena_generation_tenant_selector_invalid") from exc
        if tenant_id != tenant_value:
            raise ValueError("athena_generation_tenant_selector_noncanonical")

        try:
            signing_key = self._resolve_key(token)
        except PyJWKClientError as exc:
            raise AthenaGenerationIdentityUnavailable(
                "athena_generation_jwks_unavailable"
            ) from exc
        key = getattr(signing_key, "key", signing_key)
        try:
            claims = jwt.decode(
                token,
                key=key,
                algorithms=[self.ALGORITHM],
                audience=self._audience,
                issuer=self._issuer,
                leeway=self.CLOCK_SKEW_SECONDS,
                options={
                    "require": ["iss", "aud", "sub", "iat", "exp", "scope"],
                    "verify_signature": True,
                    "verify_exp": True,
                    "verify_iat": True,
                    "verify_nbf": True,
                    "verify_iss": True,
                    "verify_aud": True,
                },
            )
        except InvalidTokenError as exc:
            raise ValueError("athena_generation_bearer_untrusted") from exc

        if claims.get("iss") != self._issuer or claims.get("aud") != self._audience:
            raise ValueError("athena_generation_issuer_or_audience_mismatch")

        subject = claims.get("sub")
        issued_at = claims.get("iat")
        expires_at = claims.get("exp")
        scope_claim = claims.get("scope")
        if (
            not isinstance(subject, str)
            or self.SUBJECT_PATTERN.fullmatch(subject) is None
            or type(issued_at) is not int
            or type(expires_at) is not int
            or expires_at <= issued_at
            or expires_at - issued_at > self.MAX_TOKEN_LIFETIME_SECONDS
        ):
            raise ValueError("athena_generation_identity_claims_invalid")
        if isinstance(scope_claim, str):
            scopes = frozenset(scope_claim.split())
        elif isinstance(scope_claim, list) and all(isinstance(x, str) for x in scope_claim):
            scopes = frozenset(scope_claim)
        else:
            raise ValueError("athena_generation_scope_claim_invalid")
        if self.REQUIRED_SCOPE not in scopes:
            raise ValueError("athena_generation_scope_required")

        # Authentik subject is mapped to the exact canonical membership subject.
        # No token tenant claim, forwarded identity, or client-supplied role is trusted.
        try:
            membership = self._membership_reader(subject, tenant_id)
        except Exception as exc:
            raise AthenaGenerationIdentityUnavailable(
                "athena_generation_membership_reader_unavailable"
            ) from exc
        if (
            type(membership) is not TenantMembership
            or membership.user_id != subject
            or membership.tenant_id != tenant_id
            or membership.status != "active"
            or membership.can("read") is not True
        ):
            raise ValueError("athena_generation_active_tenant_membership_required")

        principal = {
            "issuer": self._issuer,
            "subject": subject,
            "tenant_id": tenant_id,
            "membership_role": membership.role,
            "audience": self._audience,
            "scopes": [self.REQUIRED_SCOPE],
        }
        request.state.authenticated_principal = dict(principal)
        return principal


def build_authentik_athena_generation_authenticator_from_env(
    membership_reader: Callable[[str, str], TenantMembership | None],
    environ: Mapping[str, str] | None = None,
) -> AuthentikAthenaGenerationAuthenticator | None:
    """Build only from explicit generation-specific Authentik configuration."""
    source = os.environ if environ is None else environ
    names = (
        "EMPIRE_ATHENA_GENERATION_AUTHENTIK_ISSUER",
        "EMPIRE_ATHENA_GENERATION_AUTHENTIK_AUDIENCE",
        "EMPIRE_ATHENA_GENERATION_AUTHENTIK_JWKS_URI",
    )
    values = {name: str(source.get(name, "")).strip() for name in names}
    configured = [bool(value) for value in values.values()]
    if not any(configured):
        return None
    if not all(configured):
        raise ValueError("athena_generation_authentik_configuration_incomplete")
    return AuthentikAthenaGenerationAuthenticator(
        issuer=values[names[0]],
        audience=values[names[1]],
        jwks_uri=values[names[2]],
        membership_reader=membership_reader,
    )
