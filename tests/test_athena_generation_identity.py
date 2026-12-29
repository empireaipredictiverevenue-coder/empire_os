from __future__ import annotations

from types import SimpleNamespace
import time
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt import PyJWKClientError
from starlette.requests import Request

from empire_os.athena_generation_identity import (
    AuthentikAthenaGenerationAuthenticator,
    build_authentik_athena_generation_authenticator_from_env,
)
from empire_os.saas_scale import TenantMembership


ISSUER = "https://identity.empire.example/application/o/athena-generation/"
AUDIENCE = "empire-athena-generation"
JWKS_URI = "https://identity.empire.example/application/o/athena-generation/jwks/"
TENANT = str(uuid4())
SUBJECT = "authentik-subject-001"


@pytest.fixture
def signing_keys():
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private, private.public_key()


def make_request(token: str | None = None, tenant: str | None = TENANT, extra=()):
    headers = []
    if token is not None:
        headers.append((b"authorization", ("Bearer " + token).encode()))
    if tenant is not None:
        headers.append((b"x-empire-tenant-id", tenant.encode()))
    headers.extend(extra)
    return Request({
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "scheme": "https",
        "path": "/v1/agi-control/generation",
        "raw_path": b"/v1/agi-control/generation",
        "query_string": b"",
        "headers": headers,
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 443),
    })


def token_for(private_key, **overrides):
    now = int(time.time())
    claims = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": SUBJECT,
        "iat": now,
        "nbf": now,
        "exp": now + 300,
        "scope": "openid profile athena:generation:request",
    }
    claims.update(overrides)
    return jwt.encode(
        claims, private_key, algorithm="RS256", headers={"kid": "generation-key"}
    )


def authenticator(public_key, reader=None):
    membership_reader = reader or (
        lambda subject, tenant: TenantMembership(
            tenant_id=tenant, user_id=subject, role="owner", status="active"
        )
    )
    return AuthentikAthenaGenerationAuthenticator(
        issuer=ISSUER,
        audience=AUDIENCE,
        jwks_uri=JWKS_URI,
        membership_reader=membership_reader,
        signing_key_resolver=lambda _token: SimpleNamespace(key=public_key),
    )


def test_authentik_subject_requires_exact_live_canonical_tenant_membership(signing_keys):
    private, public = signing_keys
    request = make_request(token_for(private))
    seen = []
    verifier = authenticator(
        public,
        lambda subject, tenant: (
            seen.append((subject, tenant))
            or TenantMembership(tenant_id=tenant, user_id=subject, role="operator")
        ),
    )

    principal = verifier(request)

    assert seen == [(SUBJECT, TENANT)]
    assert principal == {
        "issuer": ISSUER,
        "subject": SUBJECT,
        "tenant_id": TENANT,
        "membership_role": "operator",
        "audience": AUDIENCE,
        "scopes": ["athena:generation:request"],
    }
    assert request.state.authenticated_principal == principal


@pytest.mark.parametrize(
    "overrides",
    [
        {"iss": "https://attacker.example/"},
        {"aud": "another-service"},
        {"aud": [AUDIENCE, "another-service"]},
        {"scope": "openid profile"},
        {"sub": ""},
        {"exp": int(time.time()) - 60},
        {"exp": int(time.time()) + 3600},
    ],
)
def test_authentik_rejects_invalid_or_wrong_audience_generation_tokens(signing_keys, overrides):
    private, public = signing_keys
    request = make_request(token_for(private, **overrides))
    with pytest.raises(ValueError):
        authenticator(public)(request)
    assert not hasattr(request.state, "authenticated_principal")


def test_tenant_selector_is_not_trusted_without_membership_reader(signing_keys):
    private, public = signing_keys
    request = make_request(token_for(private), tenant=str(uuid4()))
    with pytest.raises(ValueError, match="active_tenant_membership_required"):
        authenticator(public, lambda _subject, _tenant: None)(request)
    assert not hasattr(request.state, "authenticated_principal")


def test_disabled_or_wrong_subject_membership_is_rejected(signing_keys):
    private, public = signing_keys
    request = make_request(token_for(private))
    wrong = TenantMembership(tenant_id=TENANT, user_id="other-subject", role="owner")
    with pytest.raises(ValueError, match="active_tenant_membership_required"):
        authenticator(public, lambda _subject, _tenant: wrong)(request)

    request = make_request(token_for(private))
    disabled = TenantMembership(
        tenant_id=TENANT, user_id=SUBJECT, role="owner", status="disabled"
    )
    with pytest.raises(ValueError, match="active_tenant_membership_required"):
        authenticator(public, lambda _subject, _tenant: disabled)(request)


def test_missing_or_duplicate_identity_headers_fail_closed(signing_keys):
    private, public = signing_keys
    token = token_for(private)
    with pytest.raises(ValueError, match="bearer_and_tenant_selector_required"):
        authenticator(public)(make_request(token, tenant=None))
    duplicate = make_request(
        token,
        extra=((b"x-empire-tenant-id", TENANT.encode()),),
    )
    with pytest.raises(ValueError, match="bearer_and_tenant_selector_required"):
        authenticator(public)(duplicate)


def test_noncanonical_tenant_selector_rejected_before_membership_lookup(signing_keys):
    private, public = signing_keys
    called = []
    request = make_request(token_for(private), tenant=TENANT.upper())
    with pytest.raises(ValueError, match="tenant_selector_noncanonical"):
        authenticator(public, lambda *_: called.append(True))(request)
    assert called == []


def test_jwks_outage_is_unavailable_not_anonymous_success(signing_keys):
    verifier = AuthentikAthenaGenerationAuthenticator(
        issuer=ISSUER,
        audience=AUDIENCE,
        jwks_uri=JWKS_URI,
        membership_reader=lambda *_: None,
        signing_key_resolver=lambda _token: (_ for _ in ()).throw(
            PyJWKClientError("unavailable")
        ),
    )
    from empire_os.agi_generation import AgiGenerationIdentityUnavailable
    with pytest.raises(AgiGenerationIdentityUnavailable):
        verifier(make_request("header.payload.signature"))


def test_environment_factory_is_opt_in_and_requires_complete_configuration():
    assert build_authentik_athena_generation_authenticator_from_env(
        lambda *_: None, {}
    ) is None
    with pytest.raises(ValueError, match="configuration_incomplete"):
        build_authentik_athena_generation_authenticator_from_env(
            lambda *_: None,
            {"EMPIRE_ATHENA_GENERATION_AUTHENTIK_ISSUER": ISSUER},
        )
