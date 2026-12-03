import json
import asyncio
import httpx
from datetime import datetime, timezone

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi import FastAPI

from empire_os.analytics.trusted_collection_admission import AdmissionHeld, TrustedCollectionAdmission
from empire_os.analytics.native_branded_links import ApprovedLink, BrandedLinkRegistry
from empire_os.analytics.dormant_event_ingress import build_dormant_event_ingress, NATIVE_PATH, TEST_GUARD_NAME, TEST_GUARD_VALUE

TENANT = '123e4567-e89b-42d3-a456-426614174000'
NOW = datetime(2026, 12, 3, tzinfo=timezone.utc)
SESSION = 'a' * 64
HEADERS = {'origin': 'https://empire-ai.co.uk', 'sec-fetch-site': 'same-origin', 'content-type': 'application/json'}


def public(key):
    return key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)


def admission(**kwargs):
    return TrustedCollectionAdmission(tenant_id=TENANT, acquisition_verify_public_key=public(Ed25519PrivateKey.generate()),
        consent_verify_public_key=public(Ed25519PrivateKey.generate()), acquisition_signing_key_id='source-test-v1',
        consent_signing_key_id='consent-test-v1', event_digest_key=b'e'*32,
        session_digest_key=b's'*32, approved_page_keys=kwargs.pop('pages', frozenset({'branded_link_redirect'})),
        policy_revision='policy1', verified_owner_config=True, **kwargs)


def test_native_admission_requires_opt_in_and_page():
    args = dict(session_digest=SESSION, event_nonce='1'*32, event_kind='branded_link_redirect',
                page_key='branded_link_redirect', occurred_at=NOW, now=NOW)
    with pytest.raises(AdmissionHeld): admission().prepare_event(**args)
    with pytest.raises(AdmissionHeld): admission(pages=frozenset({'home'}), allow_native_branded_link_redirect=True)
    a = admission(allow_native_branded_link_redirect=True)
    assert a.prepare_event(**args)[4:6] == ('branded_link_redirect', 'branded_link_redirect')
    with pytest.raises(AdmissionHeld): a.prepare_event(**{**args, 'page_key': 'home'})


def test_native_http_signed_scope_and_default_guard(monkeypatch):
    monkeypatch.setenv(TEST_GUARD_NAME, TEST_GUARD_VALUE)
    key = Ed25519PrivateKey.generate()
    link = ApprovedLink(TENANT, 'empire-ai.co.uk', 'go.empire-ai.co.uk', 'summer', 'https://example.com/', 'campaign1', 'proof1')
    payload = dict(tenant_id=TENANT, property_key=link.property_key, host=link.host, slug=link.slug,
                   campaign_id=link.campaign_id, session_digest=SESSION, event_nonce='1'*32,
                   occurred_at=NOW.isoformat().replace('+00:00', 'Z'))
    def signed(data):
        raw = json.dumps(data, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False).encode('ascii')
        return {**data, 'signature': key.sign(b'empire-native-redirect-054:' + raw).hex()}
    accepted = []
    config = dict(registry=BrandedLinkRegistry([link]), host_authority=lambda: (TENANT, link.property_key, link.host),
                  session_authority=lambda: SESSION, consent_authority=lambda *_: True, event_public_key=public(key),
                  admission=admission(allow_native_branded_link_redirect=True),
                  accept=lambda *args: accepted.append(args) or 'accepted', now=NOW)
    def client(**kw):
        app = FastAPI()
        app.include_router(build_dormant_event_ingress(**kw))
        return app
    def post(app, body):
        async def send():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=('127.0.0.1', 1234)), base_url='http://test') as c:
                return await c.post(NATIVE_PATH, json=body, headers=HEADERS)
        return asyncio.run(send())
    envelope = {'slug': link.slug, 'signed_event': signed(payload)}
    assert post(client(), envelope).status_code == 404
    c = client(allow_local_test_simulation=True, approved_paths=['/'], resolve_server_consent=lambda _: True,
               resolve_server_channel=lambda _: 'direct', clock=lambda: NOW, native_redirect_config=config)
    r = post(c, envelope)
    assert r.status_code == 303 and r.headers['location'] == link.destination and len(accepted) == 1
    for field in ('host', 'slug', 'campaign_id', 'tenant_id', 'property_key', 'session_digest'):
        bad = {**payload, field: 'other'}
        assert post(c, {'slug': link.slug, 'signed_event': signed(bad)}).status_code == 422
    assert len(accepted) == 1
    config['consent_authority'] = lambda *_: False
    assert post(c, {'slug': link.slug, 'signed_event': None}).status_code == 303
    assert len(accepted) == 1
    monkeypatch.delenv(TEST_GUARD_NAME)
    assert post(c, envelope).status_code == 503
