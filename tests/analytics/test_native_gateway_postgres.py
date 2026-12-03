from empire_os.affiliate_ingress import create_affiliate_ingress_router
"""Synthetic HTTP-to-PostgreSQL acceptance; only run via isolated fixture runner."""
import asyncio
import os
import re
import stat
from datetime import datetime, timezone
from pathlib import Path

import httpx
import psycopg
import pytest
from fastapi import FastAPI
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from empire_os.analytics.native_branded_links import ApprovedLink, BrandedLinkRegistry
from empire_os.analytics.native_redirect_gateway import build_native_redirect_handler
from empire_os.analytics.trusted_collection_admission import TrustedCollectionAdmission

TENANT = '123e4567-e89b-42d3-a456-426614174000'
SESSION = 'a' * 64
DB = 'empire_analytics_fixture'
LINK = ApprovedLink(TENANT, 'empire-ai.co.uk', 'empire-ai.co.uk', 'summer',
                    'https://example.com/', 'campaign1', 'proof1')


def fixture_connect(user):
    # Never accept a DSN, arbitrary database, host, user, or libpq environment.
    socket = os.environ.get('NATIVE_GATEWAY_FIXTURE_SOCKET', '')
    port = os.environ.get('NATIVE_GATEWAY_FIXTURE_PORT', '')
    path = Path(socket)
    if (not re.fullmatch(r'/tmp/native-gateway-fixture\.[A-Za-z0-9]{8}', socket)
            or str(path.resolve()) != socket or port != '55439'
            or user not in {'fixture', 'native_fixture_login', 'empire_analytics_maintenance_login'}
            or not path.is_dir() or path.stat().st_uid != os.getuid()
            or stat.S_IMODE(path.stat().st_mode) != 0o700
            or not (path / 'data' / 'PG_VERSION').is_file()
            or any(k.startswith('PG') for k in os.environ)):
        raise ValueError('isolated fixture connection required')
    return psycopg.connect(host=socket, port=port, dbname=DB, user=user,
                           connect_timeout=3, sslmode='disable')


def public(key):
    return key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)


def test_gateway_database_lifecycle():
    admin = fixture_connect('fixture')
    admin.autocommit = True
    with admin.cursor() as c:
        c.execute("INSERT INTO public.empire_tenant_role_bindings(role_name,tenant_id) VALUES ('native_fixture_login',%s)", (TENANT,))
        c.execute("INSERT INTO public.empire_analytics_sessions(tenant_id,session_digest,acquisition_channel,source_evidence_kind,policy_revision,opened_at,expires_at) VALUES (%s,%s,'organic_video','server_verified_referral','policy1',clock_timestamp()-interval '1 minute',clock_timestamp()+interval '20 minutes')", (TENANT, SESSION))
        c.execute("INSERT INTO public.empire_analytics_consent_decisions(tenant_id,session_digest,revision,decision,policy_revision,evidence_sha256,evidence_class) VALUES (%s,%s,1,'granted','policy1',%s,'SERVER_VERIFIED_CMP_DECISION')", (TENANT, SESSION, 'b'*64))
        c.execute("INSERT INTO public.empire_analytics_native_bindings(tenant_id,property_key,host,link_slug,campaign_id,session_digest,evidence_ref) VALUES (%s,'empire-ai.co.uk','empire-ai.co.uk','summer','campaign1',%s,'proof1')", (TENANT, SESSION))
        c.execute('CREATE ROLE empire_analytics_maintenance_login LOGIN NOSUPERUSER NOBYPASSRLS')
        c.execute('GRANT EXECUTE ON FUNCTION public.empire_analytics_erase_session(uuid,text,text,text,text) TO empire_analytics_maintenance_login')
    with fixture_connect('native_fixture_login') as restricted:
        with restricted.cursor() as c:
            c.execute('SELECT session_user, current_user, rolsuper, rolbypassrls FROM pg_roles WHERE rolname=current_user')
            assert c.fetchone() == ('native_fixture_login', 'native_fixture_login', False, False)
            with pytest.raises(psycopg.Error):
                c.execute('SELECT * FROM public.empire_analytics_native_bindings')
        restricted.rollback()
    admission = TrustedCollectionAdmission(tenant_id=TENANT,
        acquisition_verify_public_key=public(Ed25519PrivateKey.generate()),
        consent_verify_public_key=public(Ed25519PrivateKey.generate()), acquisition_signing_key_id='source-test-v1',
        consent_signing_key_id='consent-test-v1', event_digest_key=b'e'*32,
        session_digest_key=b's'*32, approved_page_keys=frozenset({'branded_link_redirect'}),
        policy_revision='policy1', verified_owner_config=True, allow_native_branded_link_redirect=True)
    state = {'consent': False, 'scope': (TENANT, LINK.property_key, LINK.host)}
    app = FastAPI()
    app.include_router(create_affiliate_ingress_router(native_handler=build_native_redirect_handler(registry=BrandedLinkRegistry([LINK]),
        host_authority=lambda request: state['scope'], session_authority=lambda request: SESSION,
        consent_authority=lambda *args: state['consent'], signing_key=Ed25519PrivateKey.generate(),
        admission=admission, connect=lambda: fixture_connect('native_fixture_login'),
        clock=lambda: datetime.now(timezone.utc))))

    async def get():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='https://empire-ai.co.uk') as client:
            return await client.get('/r/summer?consent=true', headers={'x-consent': 'true'})
    def request(): return asyncio.run(get())
    def receipts():
        with admin.cursor() as c:
            c.execute('SELECT native_host,native_campaign_id,session_digest FROM public.empire_analytics_event_receipts')
            return c.fetchall()
    for value in (False, None):
        state['consent'] = value
        assert request().status_code == 303
        assert receipts() == []
    state['consent'] = True
    state['scope'] = (TENANT, LINK.property_key, 'wrong.example')
    assert request().status_code == 404
    assert receipts() == []
    state['scope'] = (TENANT, LINK.property_key, LINK.host)
    response = request()
    assert response.status_code == 303 and response.headers['location'] == LINK.destination
    assert receipts() == [(LINK.host, LINK.campaign_id, SESSION)]
    with admin.cursor() as c:
        c.execute("INSERT INTO public.empire_analytics_consent_decisions(tenant_id,session_digest,revision,decision,policy_revision,evidence_sha256,evidence_class) VALUES (%s,%s,2,'revoked','policy1',%s,'SERVER_VERIFIED_CMP_DECISION')", (TENANT, SESSION, 'b'*64))
    # Even a stale granting authority cannot bypass current database consent.
    assert request().status_code == 503
    assert receipts() == [(LINK.host, LINK.campaign_id, SESSION)]
    state['consent'] = False
    assert request().status_code == 303
    assert len(receipts()) == 1
    with fixture_connect('empire_analytics_maintenance_login') as maintenance:
        with maintenance.cursor() as c:
            c.execute("SELECT * FROM public.empire_analytics_erase_session(%s,'empire-ai.co.uk',%s,'VERIFIED_ERASURE_REQUEST',%s)", (TENANT, SESSION, 'c'*64))
    assert receipts() == []
    admin.close()


def test_fixture_connection_rejects_nonfixture_settings(monkeypatch, tmp_path):
    monkeypatch.setenv('NATIVE_GATEWAY_FIXTURE_SOCKET', str(tmp_path))
    monkeypatch.setenv('NATIVE_GATEWAY_FIXTURE_PORT', '55439')
    with pytest.raises(ValueError):
        fixture_connect('fixture')
    monkeypatch.setenv('NATIVE_GATEWAY_FIXTURE_SOCKET', '/var/run/postgresql')
    with pytest.raises(ValueError):
        fixture_connect('fixture')
    monkeypatch.setenv('NATIVE_GATEWAY_FIXTURE_PORT', '5432')
    with pytest.raises(ValueError):
        fixture_connect('fixture')
