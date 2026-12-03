"""Current-schema native writer tests: isolated fixture only, real session_user."""
import os
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

DSN = os.getenv('DUB_FIXTURE_DSN')
TENANT = '11111111-1111-1111-1111-111111111111'
SESSION = 'a' * 64
SQL = 'SELECT public.empire_analytics_native_accept(%s,%s,%s,%s,%s,%s,%s,%s,%s)'

@unittest.skipUnless(DSN, 'isolated PostgreSQL fixture not configured')
class RestrictedNativeTests(unittest.TestCase):
    def setUp(self):
        import psycopg2
        self.pg = psycopg2
        self.admin = psycopg2.connect(DSN); self.admin.autocommit = True
        with self.admin.cursor() as c:
            c.execute('TRUNCATE public.empire_analytics_consent_decisions, public.empire_analytics_sessions CASCADE')
            c.execute("INSERT INTO public.empire_tenant_role_bindings(role_name,tenant_id) VALUES ('native_fixture_login',%s) ON CONFLICT(role_name) DO UPDATE SET tenant_id=excluded.tenant_id,active=true", (TENANT,))
            c.execute("INSERT INTO public.empire_analytics_sessions(tenant_id,session_digest,acquisition_channel,source_evidence_kind,policy_revision,opened_at,expires_at) VALUES (%s,%s,'organic_video','server_verified_referral','policy1',clock_timestamp()-interval '1 minute',clock_timestamp()+interval '20 minutes')", (TENANT, SESSION))
            c.execute("INSERT INTO public.empire_analytics_consent_decisions(tenant_id,session_digest,revision,decision,policy_revision,evidence_sha256,evidence_class) VALUES (%s,%s,1,'granted','policy1',%s,'SERVER_VERIFIED_CMP_DECISION')", (TENANT, SESSION, 'b'*64))
            c.execute("INSERT INTO public.empire_analytics_native_bindings(tenant_id,property_key,host,link_slug,campaign_id,session_digest,evidence_ref) VALUES (%s,'empire-ai.co.uk','go.empire-ai.co.uk','summer','campaign1',%s,'proof1')", (TENANT, SESSION))
        self.args = (TENANT, 'c'*64, SESSION, datetime.now(timezone.utc), 'd'*64, 'campaign1', 'summer', 'go.empire-ai.co.uk', 'branded_link_redirect')
        self.conn = self.connect(); self.conn.autocommit = True
    def connect(self):
        return self.pg.connect(DSN.replace('user=fixture', 'user=native_fixture_login'))
    def tearDown(self):
        self.conn.close(); self.admin.close()
    def call(self, args=None):
        with self.conn.cursor() as c:
            c.execute(SQL, args or self.args); return c.fetchone()[0]
    def test_identity_binding_and_direct_denial(self):
        with self.conn.cursor() as c:
            c.execute('SELECT session_user, current_user'); self.assertEqual(c.fetchone(), ('native_fixture_login','native_fixture_login'))
            for query in ('INSERT INTO public.empire_analytics_event_receipts DEFAULT VALUES', 'SELECT * FROM public.empire_analytics_native_bindings', 'SET ROLE empire_analytics_native_writer'):
                with self.assertRaises(self.pg.Error): c.execute(query)
        for args in [( '22222222-2222-2222-2222-222222222222',)+self.args[1:], self.args[:5]+('other',)+self.args[6:], self.args[:6]+('other',)+self.args[7:]]:
            with self.assertRaises(self.pg.Error): self.call(args)
        with self.admin.cursor() as c: c.execute('UPDATE public.empire_analytics_native_bindings SET active=false')
        with self.assertRaises(self.pg.Error): self.call()
    def test_wrong_host_denied_for_same_binding(self):
        wrong = self.args[:7] + ('other.empire-ai.co.uk',) + self.args[8:]
        with self.assertRaises(self.pg.Error): self.call(wrong)
        with self.assertRaises(self.pg.Error): self.call(self.args[:7] + ('Go.empire-ai.co.uk',) + self.args[8:])
        self.assertEqual(self.call(), 'accepted')
        with self.assertRaises(self.pg.Error): self.call(wrong)
        self.assertEqual(self.call(), 'duplicate')
        with self.admin.cursor() as c:
            c.execute('SELECT native_host FROM public.empire_analytics_event_receipts')
            self.assertEqual(c.fetchone()[0], 'go.empire-ai.co.uk')
    def test_replay_same_second_and_current_consent(self):
        self.assertEqual(self.call(),'accepted'); self.assertEqual(self.call(),'duplicate')
        self.assertEqual(self.call(self.args[:4]+('e'*64,)+self.args[5:]),'conflict')
        self.assertEqual(self.call(self.args[:1]+('f'*64,)+self.args[2:]),'accepted')
        with self.admin.cursor() as c:
            c.execute('SELECT count(*), count(DISTINCT occurred_at) FROM public.empire_analytics_event_receipts'); self.assertEqual(c.fetchone(), (2,1))
            c.execute("INSERT INTO public.empire_analytics_consent_decisions(tenant_id,session_digest,revision,decision,policy_revision,evidence_sha256,evidence_class) VALUES (%s,%s,2,'revoked','policy1',%s,'SERVER_VERIFIED_CMP_DECISION')", (TENANT, SESSION, 'b'*64))
        with self.assertRaises(self.pg.Error): self.call()
    def test_concurrent_replay_and_conflict(self):
        def race(payloads):
            barrier = threading.Barrier(2)
            def run(args):
                conn = self.connect()
                try:
                    barrier.wait(timeout=5)
                    with conn.cursor() as c: c.execute(SQL,args); result=c.fetchone()[0]
                    conn.commit(); return result
                finally: conn.close()
            with ThreadPoolExecutor(max_workers=2) as pool: return list(pool.map(run,payloads))
        self.assertCountEqual(race([self.args,self.args]), ['accepted','duplicate'])
        fresh=self.args[:1]+('f'*64,)+self.args[2:]
        self.assertCountEqual(race([fresh,fresh[:4]+('e'*64,)+fresh[5:]]), ['accepted','conflict'])
    def test_055_erasure(self):
        self.assertEqual(self.call(),'accepted')
        with self.admin.cursor() as c:
            c.execute('CREATE ROLE empire_analytics_maintenance_login LOGIN NOSUPERUSER NOBYPASSRLS')
            c.execute('GRANT EXECUTE ON FUNCTION public.empire_analytics_erase_session(uuid,text,text,text,text) TO empire_analytics_maintenance_login')
        try:
            conn=self.pg.connect(DSN.replace('user=fixture','user=empire_analytics_maintenance_login'))
            try:
                with conn.cursor() as c: c.execute("SELECT * FROM public.empire_analytics_erase_session(%s,'empire-ai.co.uk',%s,'VERIFIED_ERASURE_REQUEST',%s)",(TENANT,SESSION,'c'*64))
                conn.commit()
            finally: conn.close()
            with self.admin.cursor() as c:
                for table in ('empire_analytics_event_receipts','empire_analytics_native_bindings','empire_analytics_sessions'):
                    c.execute('SELECT count(*) FROM public.'+table); self.assertEqual(c.fetchone()[0],0)
        finally:
            with self.admin.cursor() as c:
                c.execute('REVOKE EXECUTE ON FUNCTION public.empire_analytics_erase_session(uuid,text,text,text,text) FROM empire_analytics_maintenance_login'); c.execute('DROP ROLE empire_analytics_maintenance_login')
