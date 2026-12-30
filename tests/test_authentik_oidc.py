from __future__ import annotations

from types import SimpleNamespace
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt import PyJWKClientError

from empire_os.authentik_oidc import (
    AuthentikIdentityUnavailable,
    AuthentikOIDCTaskEvidenceAuthorizer,
    build_authentik_task_evidence_authorizer_from_env,
    build_authentik_founder_solar_authorizer_from_env,
    FOUNDER_SOLAR_SCOPE,
)


ISSUER = "https://identity.empire.example/application/o/athena/"
AUDIENCE = "empire-athena"
JWKS_URI = "https://identity.empire.example/application/o/athena/jwks/"


@pytest.fixture
def signing_keys():
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private, private.public_key()


def request_with(token: str | None = None):
    headers = {}
    if token is not None:
        headers["authorization"] = "Bearer " + token
    # Deliberately omit forwarded identity headers and cookies from this stub.
    return SimpleNamespace(headers=headers, state=SimpleNamespace())


def token_for(private_key, **overrides):
    now = int(time.time())
    claims = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": "founder-subject-001",
        "iat": now,
        "nbf": now,
        "exp": now + 300,
        "groups": ["founder"],
        "scope": "openid profile athena:task-evidence:read",
    }
    claims.update(overrides)
    return jwt.encode(claims, private_key, algorithm="RS256", headers={"kid": "test-key"})


def authorizer(public_key):
    return AuthentikOIDCTaskEvidenceAuthorizer(
        issuer=ISSUER,
        audience=AUDIENCE,
        jwks_uri=JWKS_URI,
        signing_key_resolver=lambda _token: SimpleNamespace(key=public_key),
    )


def test_authentik_accepts_valid_short_lived_founder_access_token(signing_keys):
    private, public = signing_keys
    request = request_with(token_for(private))

    assert authorizer(public)(request) is True
    assert request.state.authenticated_principal == {
        "issuer": ISSUER,
        "subject": "founder-subject-001",
        "groups": ["founder"],
        "scopes": ["athena:task-evidence:read"],
        "audience": AUDIENCE,
    }


@pytest.mark.parametrize(
    "overrides",
    [
        {"iss": "https://attacker.example/"},
        {"aud": "another-application"},
        {"groups": ["operator"]},
        {"scope": "openid profile"},
        {"groups": "founder"},
        {"sub": ""},
        {"exp": int(time.time()) - 60},
        {"exp": int(time.time()) + 3600},
    ],
)
def test_authentik_rejects_invalid_or_overprivileged_claims(signing_keys, overrides):
    private, public = signing_keys
    request = request_with(token_for(private, **overrides))

    assert authorizer(public)(request) is False
    assert not hasattr(request.state, "authenticated_principal")


def test_authentik_rejects_unsigned_or_tampered_token(signing_keys):
    private, public = signing_keys
    valid = token_for(private)
    header, payload, signature = valid.split(".")
    tampered = header + "." + payload + "." + ("A" if signature[0] != "A" else "B") + signature[1:]

    assert authorizer(public)(request_with(tampered)) is False
    assert authorizer(public)(request_with("eyJhbGciOiJub25lIn0.eyJzdWIiOiJmb3VuZGVyIn0.")) is False


def test_authentik_does_not_trust_forwarded_identity_or_non_bearer_tokens():
    verifier = AuthentikOIDCTaskEvidenceAuthorizer(
        issuer=ISSUER,
        audience=AUDIENCE,
        jwks_uri=JWKS_URI,
        signing_key_resolver=lambda _token: pytest.fail("must not resolve a key"),
    )
    request = SimpleNamespace(
        headers={
            "x-authentik-username": "founder",
            "x-authentik-groups": "founder",
            "x-forwarded-user": "founder",
            "cookie": "session=founder",
        },
        state=SimpleNamespace(),
    )

    assert verifier(request) is False


def test_authentik_jwks_outage_fails_closed_as_unavailable():
    def unavailable(_token):
        raise PyJWKClientError("JWKS endpoint unavailable")

    verifier = AuthentikOIDCTaskEvidenceAuthorizer(
        issuer=ISSUER,
        audience=AUDIENCE,
        jwks_uri=JWKS_URI,
        signing_key_resolver=unavailable,
    )
    with pytest.raises(AuthentikIdentityUnavailable):
        verifier(request_with("header.payload.signature"))


def test_authentik_requires_https_and_same_origin_jwks():
    with pytest.raises(ValueError, match="must_be_https_url"):
        AuthentikOIDCTaskEvidenceAuthorizer(
            issuer="http://identity.empire.example/",
            audience=AUDIENCE,
            jwks_uri=JWKS_URI,
        )
    with pytest.raises(ValueError, match="host_must_match"):
        AuthentikOIDCTaskEvidenceAuthorizer(
            issuer=ISSUER,
            audience=AUDIENCE,
            jwks_uri="https://attacker.example/jwks/",
        )


def test_authentik_env_factory_is_disabled_without_configuration():
    assert build_authentik_task_evidence_authorizer_from_env({}) is None


def test_authentik_env_factory_rejects_partial_configuration():
    with pytest.raises(ValueError, match="configuration_incomplete"):
        build_authentik_task_evidence_authorizer_from_env({
            "EMPIRE_AUTHENTIK_ISSUER": ISSUER,
        })


def test_authentik_env_factory_builds_only_from_explicit_configuration():
    verifier = build_authentik_task_evidence_authorizer_from_env({
        "EMPIRE_AUTHENTIK_ISSUER": ISSUER,
        "EMPIRE_AUTHENTIK_AUDIENCE": AUDIENCE,
        "EMPIRE_AUTHENTIK_JWKS_URI": JWKS_URI,
    })

    assert isinstance(verifier, AuthentikOIDCTaskEvidenceAuthorizer)



def test_solar_authorizer_uses_distinct_scope_and_rejects_task_evidence_scope(signing_keys):
    private, public = signing_keys
    verifier = AuthentikOIDCTaskEvidenceAuthorizer(
        issuer=ISSUER,
        audience=AUDIENCE,
        jwks_uri=JWKS_URI,
        signing_key_resolver=lambda _token: SimpleNamespace(key=public),
        required_scope=FOUNDER_SOLAR_SCOPE,
    )
    assert verifier(request_with(token_for(
        private, scope="openid profile " + FOUNDER_SOLAR_SCOPE,
    ))) is True
    assert verifier(request_with(token_for(private))) is False


def test_solar_authorizer_env_factory_is_separate_and_opt_in():
    assert build_authentik_founder_solar_authorizer_from_env({}) is None
    verifier = build_authentik_founder_solar_authorizer_from_env({
        "EMPIRE_AUTHENTIK_SOLAR_ISSUER": ISSUER,
        "EMPIRE_AUTHENTIK_SOLAR_AUDIENCE": "empire-founder-solar",
        "EMPIRE_AUTHENTIK_SOLAR_JWKS_URI": JWKS_URI,
    })
    assert isinstance(verifier, AuthentikOIDCTaskEvidenceAuthorizer)
    assert verifier._required_scope == FOUNDER_SOLAR_SCOPE
    assert build_authentik_task_evidence_authorizer_from_env({
        "EMPIRE_AUTHENTIK_ISSUER": ISSUER,
        "EMPIRE_AUTHENTIK_AUDIENCE": AUDIENCE,
        "EMPIRE_AUTHENTIK_JWKS_URI": JWKS_URI,
    })._required_scope == AuthentikOIDCTaskEvidenceAuthorizer.REQUIRED_SCOPE


def test_solar_authorizer_env_factory_rejects_partial_configuration():
    with pytest.raises(ValueError, match="configuration_incomplete"):
        build_authentik_founder_solar_authorizer_from_env({
            "EMPIRE_AUTHENTIK_SOLAR_ISSUER": ISSUER,
        })
