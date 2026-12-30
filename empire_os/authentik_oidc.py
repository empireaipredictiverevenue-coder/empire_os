"""Authentik OIDC trust adapter for protected ATHENA read-only endpoints.

This is a relying-party verifier, not an identity database or a replacement
for Authentik. It accepts only signed, short-lived RS256 access tokens from
one explicitly configured Authentik issuer and audience. No forwarded identity
headers, cookies, query tokens, or caller-supplied role claims are trusted.
"""
from __future__ import annotations

import os
from typing import Any, Callable, Mapping
from urllib.parse import urlsplit

import jwt
from jwt import InvalidTokenError, PyJWKClient, PyJWKClientError
from starlette.requests import Request


class AuthentikIdentityUnavailable(RuntimeError):
    """The configured identity authority could not be reached or verified."""


class AuthentikOIDCTaskEvidenceAuthorizer:
    """Verify an Authentik access token and require the Founder group."""

    ALGORITHM = "RS256"
    MAX_TOKEN_BYTES = 16_384
    MAX_TOKEN_LIFETIME_SECONDS = 900
    REQUIRED_SCOPE = "athena:task-evidence:read"
    CLOCK_SKEW_SECONDS = 30

    def __init__(
        self,
        *,
        issuer: str,
        audience: str,
        jwks_uri: str,
        allowed_groups: frozenset[str] = frozenset({"founder"}),
        signing_key_resolver: Callable[[str], Any] | None = None,
        required_scope: str = REQUIRED_SCOPE,
    ) -> None:
        self._issuer = self._https_url(issuer, "issuer")
        self._audience = str(audience or "").strip()
        if not self._audience or len(self._audience) > 256:
            raise ValueError("authentik_audience_invalid")
        self._jwks_uri = self._https_url(jwks_uri, "jwks_uri")
        issuer_host = urlsplit(self._issuer).netloc.lower()
        jwks_host = urlsplit(self._jwks_uri).netloc.lower()
        if issuer_host != jwks_host:
            raise ValueError("authentik_jwks_host_must_match_issuer")
        if not allowed_groups or any(
            not isinstance(group, str) or not group or len(group) > 128
            for group in allowed_groups
        ):
            raise ValueError("authentik_allowed_groups_invalid")
        scope = str(required_scope or "").strip()
        if not scope or len(scope) > 128 or any(ch.isspace() for ch in scope):
            raise ValueError("authentik_required_scope_invalid")
        self._required_scope = scope
        self._allowed_groups = allowed_groups
        self._resolve_key = signing_key_resolver or PyJWKClient(
            self._jwks_uri,
            cache_jwk_set=True,
            lifespan=300,
            timeout=3,
        ).get_signing_key_from_jwt

    @staticmethod
    def _https_url(value: str, field: str) -> str:
        parsed = urlsplit(str(value or "").strip())
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("authentik_" + field + "_must_be_https_url")
        return parsed.geturl()

    def authorize(self, request: Request) -> bool:
        """Return True only for a valid Founder principal; never trust proxies."""
        authorization = request.headers.get("authorization", "")
        parts = authorization.split()
        if (
            len(parts) != 2
            or parts[0].lower() != "bearer"
            or not parts[1]
            or len(parts[1].encode("utf-8")) > self.MAX_TOKEN_BYTES
        ):
            return False

        token = parts[1]
        try:
            signing_key = self._resolve_key(token)
        except PyJWKClientError as exc:
            raise AuthentikIdentityUnavailable(
                "authentik_jwks_unavailable_or_key_untrusted"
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
                    "require": ["iss", "aud", "sub", "iat", "exp", "groups", "scope"],
                    "verify_signature": True,
                    "verify_exp": True,
                    "verify_iat": True,
                    "verify_nbf": True,
                    "verify_iss": True,
                    "verify_aud": True,
                },
            )
        except InvalidTokenError:
            return False

        subject = claims.get("sub")
        issued_at = claims.get("iat")
        expires_at = claims.get("exp")
        groups = claims.get("groups")
        if (
            not isinstance(subject, str)
            or not subject
            or len(subject) > 256
            or type(issued_at) is not int
            or type(expires_at) is not int
            or expires_at <= issued_at
            or expires_at - issued_at > self.MAX_TOKEN_LIFETIME_SECONDS
            or not isinstance(groups, list)
            or len(groups) > 128
            or any(not isinstance(group, str) for group in groups)
        ):
            return False

        principal_groups = frozenset(groups)
        if not principal_groups.intersection(self._allowed_groups):
            return False
        scope_claim = claims.get("scope")
        if isinstance(scope_claim, str):
            scopes = frozenset(scope_claim.split())
        elif isinstance(scope_claim, list) and all(
            isinstance(scope, str) for scope in scope_claim
        ):
            scopes = frozenset(scope_claim)
        else:
            return False
        if self._required_scope not in scopes:
            return False

        # Keep only minimal, non-secret identity metadata on the request.
        request.state.authenticated_principal = {
            "issuer": self._issuer,
            "subject": subject,
            "groups": sorted(principal_groups.intersection(self._allowed_groups)),
            "scopes": [self._required_scope],
            "audience": self._audience,
        }
        return True

    def __call__(self, request: Request) -> bool:
        return self.authorize(request)


def _build_authentik_authorizer_from_env(
    environ: Mapping[str, str] | None,
    *,
    names: tuple[str, str, str],
    required_scope: str,
) -> AuthentikOIDCTaskEvidenceAuthorizer | None:
    source = os.environ if environ is None else environ
    values = {name: str(source.get(name, "")).strip() for name in names}
    configured = [bool(value) for value in values.values()]
    if not any(configured):
        return None
    if not all(configured):
        raise ValueError("authentik_oidc_configuration_incomplete")
    return AuthentikOIDCTaskEvidenceAuthorizer(
        issuer=values[names[0]],
        audience=values[names[1]],
        jwks_uri=values[names[2]],
        required_scope=required_scope,
    )


def build_authentik_task_evidence_authorizer_from_env(
    environ: Mapping[str, str] | None = None,
) -> AuthentikOIDCTaskEvidenceAuthorizer | None:
    """Build the existing ATHENA task-evidence authorizer from explicit settings."""
    return _build_authentik_authorizer_from_env(
        environ,
        names=(
            "EMPIRE_AUTHENTIK_ISSUER",
            "EMPIRE_AUTHENTIK_AUDIENCE",
            "EMPIRE_AUTHENTIK_JWKS_URI",
        ),
        required_scope=AuthentikOIDCTaskEvidenceAuthorizer.REQUIRED_SCOPE,
    )


FOUNDER_SOLAR_SCOPE = "founder:solar-intelligence:read"


def build_authentik_founder_solar_authorizer_from_env(
    environ: Mapping[str, str] | None = None,
) -> AuthentikOIDCTaskEvidenceAuthorizer | None:
    """Build a distinct Founder Solar read authorizer; never reuse ATHENA scope."""
    return _build_authentik_authorizer_from_env(
        environ,
        names=(
            "EMPIRE_AUTHENTIK_SOLAR_ISSUER",
            "EMPIRE_AUTHENTIK_SOLAR_AUDIENCE",
            "EMPIRE_AUTHENTIK_SOLAR_JWKS_URI",
        ),
        required_scope=FOUNDER_SOLAR_SCOPE,
    )
