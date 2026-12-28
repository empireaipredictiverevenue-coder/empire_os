# ATHENA Authentik OIDC Integration — V1

## Decision and ownership

Use the already-approved Authentik identity-edge direction from
`docs/AUTHENTIK_IDENTITY_INTAKE_2026-09-21.md`. EmpireOS remains the
application relying party and owns ATHENA's application-level authorization.
This is not a second identity platform and does not replace existing CRM or
customer-facing Supabase sessions.

The new `empire_os.authentik_oidc` module verifies Authentik-issued OIDC
access tokens for the two internal, read-only ATHENA task-evidence GET routes:

- `GET /v1/agi-control/attention/from-completion-monitor/preview`
- `GET /v1/agi-control/metacognition/task-verification/preview`

Only the `founder` group is authorized by default. No operator, partner,
customer or service role is implicitly granted access to founder task evidence.

## Verification contract

The relying party requires:

- An explicit HTTPS issuer, audience and JWKS URI supplied by the service
  environment; no discovery URL, issuer or signing key is accepted from a
  request.
- JWKS served over HTTPS on the same host as the pinned issuer.
- RS256 signature verification against the configured issuer's rotating JWKS.
- Exact issuer and audience validation.
- Required `iss`, `aud`, `sub`, `iat`, `exp` and `groups` claims.
- A maximum access-token lifetime of 15 minutes and 30 seconds clock skew.
- A non-empty subject and a bounded groups array containing `founder`.
- An Authorization Bearer token. Forwarded identity headers, cookies, query
  parameters and caller-supplied role booleans are ignored.

A valid request receives only minimal request-local principal metadata
(issuer, subject, authorized group and audience). Tokens and personal profile
claims are not logged or persisted by this adapter.

Invalid or insufficient tokens are denied. An unavailable JWKS authority
causes the protected endpoint to fail closed with service unavailable; it
never falls back to an unverified header.

## Runtime configuration

Set these values only in the protected EmpireOS service environment, never
in source control:

- `EMPIRE_AUTHENTIK_ISSUER`: exact `iss` value from the Authentik provider.
- `EMPIRE_AUTHENTIK_AUDIENCE`: exact OIDC audience/client identifier.
- `EMPIRE_AUTHENTIK_JWKS_URI`: Authentik provider's HTTPS JWKS endpoint.

All three must be present. With none configured, the authorizer remains
unconfigured and ATHENA's routes return HTTP 503. Partial or invalid
configuration is logged as an error and also leaves the routes unavailable.
No default issuer, audience, tenant or signing key is invented.

In Authentik, configure the ATHENA OIDC application/provider to issue a
`groups` claim containing the exact group name `founder`, add the dedicated
`athena:task-evidence:read` scope to the access token, use RS256 signing,
and issue access tokens no longer than 15 minutes. Protect the Authentik
administration interface and retain a tested break-glass recovery path.
The client must send the access token as an Authorization Bearer token to
EmpireOS; do not use `X-Authentik-*` or `X-Forwarded-User` headers as
authorization evidence.

## Current implementation status

Implemented in source:

- Strict Authentik OIDC verifier and JWKS key rotation cache.
- Explicit environment-based configuration factory.
- Hub composition-root wiring to ATHENA's existing authorizer callback.
- Fail-closed behaviour when configuration is absent, incomplete, invalid,
  token verification fails, or JWKS cannot be reached.
- Regression tests for valid Founder tokens, invalid issuer/audience, expiry,
  excessive lifetime, missing/incorrect groups, tampering, unsigned tokens,
  forwarded-header spoofing, HTTPS/origin validation and JWKS outage.

Not yet deployed or independently verified:

- Authentik service/container and its database/cache infrastructure.
- Authentik OIDC application/provider, Founder group membership and MFA policy.
- Protected production service environment variables.
- Browser login/session flow in OpenUI or Search Command Centre.
- End-to-end test against a real Authentik issuer and live ATHENA endpoint.

Do not set production configuration or claim the endpoints are live until
Authentik is staged, a real token is verified, anonymous and non-Founder
requests are denied, Founder access succeeds, key rotation is tested, and
recovery/rollback are independently checked. This source change does not
perform an identity cutover, deploy services, create users, or grant production
access.
