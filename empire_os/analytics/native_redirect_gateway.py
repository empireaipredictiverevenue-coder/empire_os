"""Owner-supplied native redirect adapter for the existing public gateway.

This factory is deliberately unmounted. Authorities must authenticate the request
independently and must not derive consent from request metadata or parameters.
"""
import json
import secrets
from datetime import datetime, timezone

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi import Request
from empire_os.affiliate_ingress import raw_request_host
from fastapi.responses import Response, RedirectResponse

from empire_os.analytics.native_branded_links import BrandedLinkRegistry
from empire_os.analytics.native_campaign_acceptance import decide_redirect, atomic_acceptor
from empire_os.analytics.trusted_collection_admission import TrustedCollectionAdmission

HEADERS = {'Cache-Control': 'no-store, max-age=0', 'Referrer-Policy': 'no-referrer',
           'X-Content-Type-Options': 'nosniff'}


def build_native_redirect_handler(*, registry, host_authority, session_authority,
                                 consent_authority, signing_key, admission, connect,
                                 clock=lambda: datetime.now(timezone.utc)):
    """Build only after owner provisioning; no environment-based activation.

    host_authority(request) returns a verified (tenant, property, host) tuple;
    session_authority(request) authenticates an existing server-side session;
    consent_authority(tenant, property, session) consults the existing CMP.
    connect is the restricted native writer connection factory.
    """
    if (not isinstance(registry, BrandedLinkRegistry)
            or not isinstance(admission, TrustedCollectionAdmission)
            or not isinstance(signing_key, Ed25519PrivateKey)
            or admission._allow_native is not True
            or 'branded_link_redirect' not in admission._pages
            or not all(callable(x) for x in (host_authority, session_authority,
                                              consent_authority, connect, clock))):
        raise ValueError('complete owner authority required')
    public_key = signing_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    accept = atomic_acceptor(connect)
    async def redirect(request: Request, slug: str):
        try:
            scope = host_authority(request)
            if not isinstance(scope, tuple) or len(scope) != 3:
                raise ValueError('invalid host authority')
            if scope[2] != raw_request_host(request):
                return Response(status_code=404, headers=HEADERS)
            link = registry.resolve(verified_tenant_id=scope[0], verified_property_key=scope[1],
                                    verified_host=scope[2], slug=slug)
            if link is None:
                return Response(status_code=404, headers=HEADERS)
            try:
                session = session_authority(request)
                consent = consent_authority(scope[0], scope[1], session) if session else None
            except Exception:
                session, consent = None, None
            event = None
            now = clock()
            if consent is True and session:
                if not isinstance(now, datetime) or now.tzinfo is None:
                    raise ValueError('invalid clock')
                occurrence = now.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z')
                payload = dict(tenant_id=link.tenant_id, property_key=link.property_key,
                               host=link.host, slug=link.slug, campaign_id=link.campaign_id,
                               session_digest=session, event_nonce=secrets.token_hex(16),
                               occurred_at=occurrence)
                encoded = json.dumps(payload, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=True, allow_nan=False).encode('ascii')
                event = {**payload, 'signature': signing_key.sign(
                    b'empire-native-redirect-054:' + encoded).hex()}
            decision = decide_redirect(registry=registry, host_authority=lambda: scope,
                session_authority=lambda: session, consent_authority=lambda *_: consent,
                slug=slug, signed_event=event, event_public_key=public_key,
                admission=admission, accept=accept, now=now)
            return RedirectResponse(decision.destination, status_code=303, headers=HEADERS)
        except Exception:
            return Response(status_code=503, headers=HEADERS)

    return redirect
