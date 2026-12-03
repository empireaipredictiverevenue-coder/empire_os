import os
import unittest
from pathlib import Path

T='00000000-0000-0000-0000-000000000001'
P='00000000-0000-0000-0000-000000000003'
E='00000000-0000-0000-0000-000000000004'
A='00000000-0000-0000-0000-000000000005'
S='2026-01-01 10:00Z'; F='2026-01-01 11:00Z'

@unittest.skipUnless(os.getenv('NATIVE_TEST_DSN'), 'disposable PostgreSQL fixture not running')
class Authority(unittest.TestCase):
    def setUp(self):
        import psycopg2
        dsn = psycopg2.extensions.parse_dsn(os.environ['NATIVE_TEST_DSN'])
        socket = os.environ.get('NATIVE_TEST_SOCKET', '')
        if (set(dsn) != {'host', 'port', 'dbname'} or dsn['host'] != socket
                or not socket.startswith('/tmp/native-authority-pg.')
                or Path(socket).parent != Path('/tmp') or not Path(socket, 'data', 'PG_VERSION').is_file()
                or dsn['port'] != '55439' or dsn['dbname'] != 'crm_membership_fixture'):
            raise RuntimeError('refusing non-disposable PostgreSQL connection')
        self.db = lambda user: psycopg2.connect(host=socket, port=55439, dbname='crm_membership_fixture', user=user, passfile='/dev/null')
        self.admin=self.db('native_admin'); self.issuer=self.db('native_fixture_issuer'); self.writer=self.db('native_writer_a')
        with self.admin, self.admin.cursor() as c:
            c.execute('TRUNCATE native_requests,native_appointment_requests,calnode_verified_evidence,crm_appointments,native_owner_grants,prospect_entity_links,tenant_business_entity_bindings,prospects,business_entities CASCADE')
            c.execute('INSERT INTO prospects VALUES (%s)',(P,)); c.execute('INSERT INTO business_entities VALUES (%s)',(E,))
            c.execute('INSERT INTO prospect_entity_links(prospect_id,entity_id) VALUES (%s,%s)',(P,E))
            c.execute('INSERT INTO tenant_business_entity_bindings(tenant_id,entity_id) VALUES (%s,%s)',(T,E))
    def tearDown(self):
        for c in (self.writer,self.issuer,self.admin): c.close()
    def grant(self, action='book', evidence='one', start=S, end=F):
        with self.issuer, self.issuer.cursor() as c:
            c.execute("INSERT INTO native_owner_grants VALUES (%s,%s,'actor-a',%s,%s,'host','intro',%s,%s,%s,now()+interval '1 hour',NULL)",(T,evidence,P,A,action,start,end))
    def call(self, action='book', key='one', evidence='one', start=S, end=F, connection=None, tenant=T):
        conn=connection or self.writer
        try:
            with conn.cursor() as c:
                c.execute('SELECT native_appointment_apply(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',(tenant,action,key,A,P,'host','intro',start,end,evidence)); value=c.fetchone()[0]
            conn.commit(); return value
        except Exception:
            conn.rollback(); raise
    def test_lifecycle_replay_scope_and_revocation(self):
        with self.assertRaises(Exception): self.call()
        self.grant(); self.assertEqual(self.call(),'confirmed'); self.assertEqual(self.call(),'confirmed')
        with self.assertRaises(Exception): self.call(end='2026-01-01 10:30Z')
        with self.issuer, self.issuer.cursor() as c: c.execute("UPDATE native_owner_grants SET revoked_at=now() WHERE evidence_ref='one'")
        with self.assertRaises(Exception): self.call()
        self.grant('reschedule','move','2026-01-01 11:00Z','2026-01-01 12:00Z')
        self.assertEqual(self.call('reschedule','move','move','2026-01-01 11:00Z','2026-01-01 12:00Z'),'confirmed')
        self.grant('cancel','cancel','2026-01-01 11:00Z','2026-01-01 12:00Z')
        self.assertEqual(self.call('cancel','cancel','cancel','2026-01-01 11:00Z','2026-01-01 12:00Z'),'cancelled')
        self.assertEqual(self.call('cancel','cancel','cancel','2026-01-01 11:00Z','2026-01-01 12:00Z'),'cancelled')
        with self.admin, self.admin.cursor() as c: c.execute('UPDATE prospect_entity_links SET active=false')
        with self.assertRaises(Exception): self.call('cancel','cancel','cancel','2026-01-01 11:00Z','2026-01-01 12:00Z')
    def test_function_owner_cannot_modify_identity_or_issue_grants(self):
        with self.admin.cursor() as c:
            c.execute('SET ROLE native_appointment_definer')
            for sql in ("UPDATE public.native_actor_bindings SET active=false",
                        "UPDATE public.empire_tenant_role_bindings SET active=false",
                        "UPDATE public.empire_crm_tenant_memberships SET role='owner'",
                        "INSERT INTO public.native_owner_grants SELECT * FROM public.native_owner_grants"):
                c.execute('SAVEPOINT denied')
                with self.assertRaises(Exception):
                    c.execute(sql)
                c.execute('ROLLBACK TO SAVEPOINT denied')
            c.execute('RESET ROLE')
        self.admin.rollback()

    def test_writer_and_identity(self):
        self.grant()
        for sql in ('UPDATE native_owner_grants SET revoked_at=NULL', "DELETE FROM crm_appointments", "INSERT INTO native_owner_grants SELECT * FROM native_owner_grants", "UPDATE native_actor_bindings SET subject='actor-a'", "UPDATE empire_crm_tenant_memberships SET role='owner'"):
            with self.assertRaises(Exception):
                with self.writer.cursor() as c: c.execute(sql)
            self.writer.rollback()
        # A PostgreSQL GRANT can warn without making a privilege change.
        fn = 'public.native_appointment_apply(uuid,text,text,uuid,uuid,text,text,timestamptz,timestamptz,text)'
        with self.admin, self.admin.cursor() as c:
            c.execute('CREATE ROLE native_fixture_unprivileged NOLOGIN')
            c.execute("SELECT has_function_privilege('native_fixture_unprivileged', %s, 'EXECUTE')", (fn,))
            self.assertFalse(c.fetchone()[0])
        with self.writer, self.writer.cursor() as c:
            c.execute('GRANT EXECUTE ON FUNCTION '+fn+' TO native_fixture_unprivileged')
        with self.admin, self.admin.cursor() as c:
            c.execute("SELECT has_function_privilege('native_fixture_unprivileged', %s, 'EXECUTE')", (fn,))
            self.assertFalse(c.fetchone()[0])
            c.execute('DROP ROLE native_fixture_unprivileged')
        print('UNAUTHORIZED_GRANT_NO_PRIVILEGE_CHANGE', flush=True)
        for role in ('native_writer_other','native_writer_b'):
            conn=self.db(role)
            try:
                with self.assertRaises(Exception): self.call(connection=conn)
            finally: conn.close()
        with self.issuer, self.issuer.cursor() as c: c.execute("UPDATE native_owner_grants SET expires_at=now()")
        with self.assertRaises(Exception): self.call()
    def test_cancel_replay_revocation_and_membership(self):
        self.grant(); self.call(); self.grant('cancel','wrong-target',S,'2026-01-01 10:30Z')
        with self.assertRaises(Exception): self.call('cancel','wrong-target','wrong-target',S,'2026-01-01 10:30Z')
        self.grant('cancel','cancel')
        self.assertEqual(self.call('cancel','cancel','cancel'),'cancelled')
        with self.issuer, self.issuer.cursor() as c: c.execute("UPDATE native_owner_grants SET revoked_at=now() WHERE evidence_ref='cancel'")
        with self.assertRaises(Exception): self.call('cancel','cancel','cancel')
        with self.admin, self.admin.cursor() as c: c.execute("UPDATE empire_crm_tenant_memberships SET status='disabled', revoked_at=now() WHERE subject='actor-a'")
        with self.assertRaises(Exception): self.call()
        with self.admin, self.admin.cursor() as c: c.execute("UPDATE empire_crm_tenant_memberships SET status='active', revoked_at=NULL WHERE subject='actor-a'")
    def test_membership_and_binding_rechecked_on_replay(self):
        self.grant(); self.call()
        for change, reset in (
            ("status='disabled', revoked_at=now()", "status='active', revoked_at=NULL"),
            ("valid_until=now() - interval '1 second', verified_at=now() - interval '1 day'", "valid_until=NULL"),
            ("role='viewer'", "role='operator'"),
        ):
            with self.admin, self.admin.cursor() as c: c.execute("UPDATE empire_crm_tenant_memberships SET " + change + " WHERE subject='actor-a'")
            with self.assertRaises(Exception): self.call()
            with self.admin, self.admin.cursor() as c: c.execute("UPDATE empire_crm_tenant_memberships SET " + reset + " WHERE subject='actor-a'")
        with self.admin, self.admin.cursor() as c: c.execute("UPDATE native_actor_bindings SET active=false WHERE role_name='native_writer_a'")
        with self.assertRaises(Exception): self.call()
        with self.admin, self.admin.cursor() as c: c.execute("UPDATE native_actor_bindings SET active=true WHERE role_name='native_writer_a'")
        with self.assertRaises(Exception): self.call(tenant='00000000-0000-0000-0000-000000000002')

    def test_rollback_and_overlap(self):
        self.grant()
        with self.writer.cursor() as c:
            c.execute('SELECT native_appointment_apply(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',(T,'book','one',A,P,'host','intro',S,F,'one'))
        self.writer.rollback()
        self.assertEqual(self.call(),'confirmed')
        other='00000000-0000-0000-0000-000000000006'
        with self.issuer, self.issuer.cursor() as c:
            c.execute("INSERT INTO native_owner_grants VALUES (%s,'overlap','actor-a',%s,%s,'host','intro','book',%s,%s,now()+interval '1 hour',NULL)",(T,P,other,S,F))
        with self.assertRaises(Exception):
            with self.writer.cursor() as c:
                c.execute('SELECT native_appointment_apply(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',(T,'book','overlap',other,P,'host','intro',S,F,'overlap'))
        self.writer.rollback()
