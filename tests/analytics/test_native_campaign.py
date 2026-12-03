import importlib.util
import json
import os
import sys
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

ROOT = Path(__file__).parents[2]
def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'empire_os' / 'analytics' / (name + '.py'))
    module = importlib.util.module_from_spec(spec); sys.modules[name] = module; spec.loader.exec_module(module)
    return module
native = load('native_campaign_acceptance')
links = load('native_branded_links')
DSN = os.environ.get('DUB_FIXTURE_DSN')
TENANT = '123e4567-e89b-42d3-a456-426614174000'
SESSION = 'a' * 64

class NativeTests(unittest.TestCase):
    def setUp(self):
        self.key = Ed25519PrivateKey.generate()
        self.pub = self.key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        self.link = links.ApprovedLink(TENANT, 'empire-ai.co.uk', 'go.empire-ai.co.uk', 'summer', 'https://example.com/path', 'campaign1', 'proof1')
        self.registry = links.BrandedLinkRegistry([self.link])
        self.now = datetime.now(timezone.utc)
        self.payload = dict(tenant_id=TENANT, property_key=self.link.property_key, host=self.link.host, slug=self.link.slug,
                            campaign_id=self.link.campaign_id, session_digest=SESSION, event_nonce='1'*32,
                            occurred_at=self.now.isoformat().replace('+00:00','Z'))
    def signed(self):
        encoded=json.dumps(self.payload,sort_keys=True,separators=(',', ':'),ensure_ascii=True,allow_nan=False).encode('ascii')
        return dict(self.payload, signature=self.key.sign(b'empire-native-redirect-054:'+encoded).hex())
    def decision(self, **kw):
        class Admission:
            def prepare_event(_, **e):
                return (TENANT,'empire-ai.co.uk',e['event_nonce']*2,SESSION,e['event_kind'],e['page_key'],e['occurred_at'])
        args=dict(registry=self.registry, host_authority=lambda:(TENANT,self.link.property_key,self.link.host),
                  session_authority=lambda:SESSION, consent_authority=lambda *_:True, slug=self.link.slug,
                  signed_event=self.signed(), event_public_key=self.pub, admission=Admission(),
                  accept=lambda *args:'accepted', now=self.now)
        args.update(kw); return native.decide_redirect(**args)
    def test_verified_host_reaches_acceptor(self):
        calls = []
        self.decision(accept=lambda *args: calls.append(args) or 'accepted')
        self.assertEqual(calls[0][-1], self.link.host)

    def test_atomic_adapter_passes_host(self):
        calls = []
        class Cursor:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def execute(self, query, args=None): calls.append((query, args))
            def fetchone(self): return ('accepted',)
        class Connection:
            autocommit = False
            def cursor(self): return Cursor()
            def commit(self): pass
            def rollback(self): pass
            def close(self): pass
        row = (TENANT, 'empire-ai.co.uk', 'e'*64, SESSION, 'branded_link_redirect', 'branded_link_redirect', self.now)
        self.assertEqual(native.atomic_acceptor(Connection)(row, 'd'*64, 'campaign1', 'summer', self.link.host), 'accepted')
        self.assertEqual(calls[-1][1][-2:], (self.link.host, 'branded_link_redirect'))

    def test_denied_and_unknown_redirect_without_collection(self):
        for value in (False, None):
            decision=self.decision(consent_authority=lambda *_:value, signed_event=None,
                                   accept=lambda *_:self.fail('accepted without consent'))
            self.assertEqual((decision.destination,decision.outcome,decision.set_cookie),(self.link.destination,'redirect_only',False))
    def test_signed_binding_and_destination(self):
        self.assertEqual(self.decision().outcome,'accepted')
        for field in ('tenant_id','session_digest','campaign_id','slug','host','occurred_at'):
            event=self.signed(); event[field]='altered'
            with self.subTest(field=field), self.assertRaises(ValueError): self.decision(signed_event=event)
        with self.assertRaises(ValueError): self.decision(host_authority=lambda:(TENANT,self.link.property_key,'evil.example'))
