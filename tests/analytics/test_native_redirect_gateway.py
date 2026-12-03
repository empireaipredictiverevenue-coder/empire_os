import asyncio
import json
from datetime import datetime, timezone

import httpx
import pytest
from fastapi import FastAPI
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from empire_os.analytics.native_branded_links import ApprovedLink, BrandedLinkRegistry
from empire_os.analytics.trusted_collection_admission import TrustedCollectionAdmission
from empire_os.analytics import native_redirect_gateway as gateway

TENANT = '123e4567-e89b-42d3-a456-426614174000'
NOW = datetime(2026, 12, 3, tzinfo=timezone.utc)
SESSION = 'a' * 64
LINK = ApprovedLink(TENANT, 'empire-ai.co.uk', 'go.empire-ai.co.uk', 'summer',
                    'https://example.com/', 'campaign1', 'proof1')


def pub(key):
    return key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)


def setup(consent=True, scope=(TENANT, LINK.property_key, LINK.host)):
    key = Ed25519PrivateKey.generate()
    admission = TrustedCollectionAdmission(tenant_id=TENANT,
        acquisition_verify_public_key=pub(Ed25519PrivateKey.generate()),
        consent_verify_public_key=pub(Ed25519PrivateKey.generate()), acquisition_signing_key_id='source-test-v1',
        consent_signing_key_id='consent-test-v1', event_digest_key=b'e'*32,
        session_digest_key=b's'*32, approved_page_keys=frozenset({'branded_link_redirect'}),
        policy_revision='policy1', verified_owner_config=True, allow_native_branded_link_redirect=True)
    calls = []
    class Cursor:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def execute(self, sql, args=None): calls.append((sql, args))
        def fetchone(self): return ('accepted',)
    class Connection:
        autocommit = False
        def cursor(self): return Cursor()
        def commit(self): calls.append(('commit', None))
        def rollback(self): calls.append(('rollback', None))
        def close(self): pass
    def connect():
        calls.append(('connect', None))
        return Connection()
    config = dict(registry=BrandedLinkRegistry([LINK]), host_authority=lambda request: scope,
                  session_authority=lambda request: SESSION, consent_authority=lambda *args: consent,
                  signing_key=key, admission=admission, connect=connect, clock=lambda: NOW)
    return config, calls


def get(app):
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='https://test') as client:
            return await client.get('/r/summer?consent=true', headers={'x-consent': 'true'})
    return asyncio.run(run())


def app_for(config=None):
    app = FastAPI()
    if config is not None:
        app.include_router(gateway.build_native_redirect_router(**config))
    return app


def test_absent_and_invalid_config():
    assert get(app_for()).status_code == 404
    config, _ = setup()
    config['signing_key'] = None
    with pytest.raises(ValueError): app_for(config)


@pytest.mark.parametrize('consent', [False, None])
def test_denied_and_unknown_redirect_without_writer(consent):
    config, calls = setup(consent)
    response = get(app_for(config))
    assert response.status_code == 303 and response.headers['location'] == LINK.destination
    assert 'set-cookie' not in response.headers and calls == []


def test_granted_signed_event_and_restricted_writer(monkeypatch):
    config, calls = setup()
    real = gateway.decide_redirect
    seen = []
    def inspect(**kwargs):
        seen.append(kwargs['signed_event'])
        return real(**kwargs)
    monkeypatch.setattr(gateway, 'decide_redirect', inspect)
    response = get(app_for(config))
    assert response.status_code == 303 and 'set-cookie' not in response.headers
    event = seen[0]
    assert set(event) == {'tenant_id', 'property_key', 'host', 'slug', 'campaign_id',
                          'session_digest', 'event_nonce', 'occurred_at', 'signature'}
    payload = {k: v for k, v in event.items() if k != 'signature'}
    assert (payload['tenant_id'], payload['property_key'], payload['host'], payload['slug'],
            payload['campaign_id'], payload['session_digest'], payload['occurred_at']) == (
            TENANT, LINK.property_key, LINK.host, LINK.slug, LINK.campaign_id, SESSION, '2026-12-03T00:00:00Z')
    encoded = json.dumps(payload, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False).encode('ascii')
    config['signing_key'].public_key().verify(bytes.fromhex(event['signature']), b'empire-native-redirect-054:' + encoded)
    sql, args = next((sql, args) for sql, args in calls if 'empire_analytics_native_accept' in sql)
    assert args[0] == TENANT and args[3] == NOW and args[5:8] == (LINK.campaign_id, LINK.slug, LINK.host)
    assert calls[-1][0] == 'commit'


@pytest.mark.parametrize('scope', [(TENANT, LINK.property_key, 'wrong.example'),
                                    ('223e4567-e89b-42d3-a456-426614174000', LINK.property_key, LINK.host)])
def test_wrong_scope_never_collects(scope):
    config, calls = setup(scope=scope)
    assert get(app_for(config)).status_code == 404
    assert calls == []
