import os
import threading
import unittest
T='00000000-0000-0000-0000-000000000001'
P='00000000-0000-0000-0000-000000000002'
A='00000000-0000-0000-0000-000000000003'
E='00000000-0000-0000-0000-000000000004'
T2='00000000-0000-0000-0000-000000000005'
A2='00000000-0000-0000-0000-000000000006'

@unittest.skipUnless(os.environ.get('CALNODE_TEST_DSN'), 'disposable PostgreSQL fixture not running')
class NativePostgresTests(unittest.TestCase):
    def setUp(self):
        import psycopg2
        self.psycopg2 = psycopg2
        self.admin = self.connect('calnode_test')
        self.owner = self.connect('calnode_fixture_owner')
        self.a = self.connect('calnode_tenant_a')
        self.b = self.connect('calnode_tenant_b')
        with self.admin:
            with self.admin.cursor() as c:
                c.execute('TRUNCATE native_appointment_requests, owner_appointment_authorizations, calnode_verified_evidence, crm_appointments, prospect_entity_links, tenant_business_entity_bindings, prospects, business_entities CASCADE')
                c.execute('UPDATE test_tenant_logins SET active=true')
                c.execute('INSERT INTO prospects VALUES (%s)', (P,))
                c.execute('INSERT INTO business_entities VALUES (%s)', (E,))
                c.execute('INSERT INTO prospect_entity_links(prospect_id,entity_id) VALUES (%s,%s)', (P,E))
                c.execute('INSERT INTO tenant_business_entity_bindings(tenant_id,entity_id) VALUES (%s,%s),(%s,%s)', (T,E,T2,E))
    def connect(self, user): return self.psycopg2.connect(os.environ['CALNODE_TEST_DSN'], user=user)
    def tearDown(self):
        for c in (self.a,self.b,self.owner,self.admin): c.close()
    def grant(self, appointment=A, tenant=T, host='host', start='2026-01-01 10:00Z', end='2026-01-01 11:00Z', evidence='one'):
        with self.owner:
            with self.owner.cursor() as c:
                c.execute("INSERT INTO owner_appointment_authorizations VALUES (%s,%s,%s,%s,%s,'intro',%s,%s,now()+interval '1 hour',NULL)", (tenant,evidence,P,appointment,host,start,end))
    def call(self, conn=None, action='book', key='key', appointment=A, tenant=T, host='host', start='2026-01-01 10:00Z', end='2026-01-01 11:00Z', evidence='one', commit=True):
        conn=conn or self.a
        try:
            with conn.cursor() as c:
                c.execute('SELECT native_appointment(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)', (tenant,action,key,appointment,P,host,'intro',start,end,evidence))
                result=c.fetchone()[0]
            if commit: conn.commit()
            return result
        except Exception:
            conn.rollback(); raise
    def test_lifecycle_replay_conflict_and_rollback(self):
        self.grant(); self.assertEqual(self.call(), 'confirmed')
        self.assertEqual(self.call(), 'confirmed')
        with self.assertRaises(Exception): self.call(end='2026-01-01 10:30Z')
        self.grant(start='2026-01-01 11:00Z',end='2026-01-01 12:00Z',evidence='two')
        self.assertEqual(self.call(action='reschedule',key='move',start='2026-01-01 11:00Z',end='2026-01-01 12:00Z',evidence='two',commit=False),'confirmed')
        self.a.rollback()
        self.assertEqual(self.call(action='reschedule',key='move',start='2026-01-01 11:00Z',end='2026-01-01 12:00Z',evidence='two'),'confirmed')
        self.assertEqual(self.call(action='cancel',key='cancel',start=None,end=None,evidence=None),'cancelled')
        self.assertEqual(self.call(action='cancel',key='cancel',start=None,end=None,evidence=None),'cancelled')
    def test_authority_and_permissions(self):
        self.grant()
        with self.assertRaises(Exception):
            with self.a.cursor() as c: c.execute("UPDATE owner_appointment_authorizations SET revoked_at=now()")
        self.a.rollback()
        with self.owner:
            with self.owner.cursor() as c: c.execute('UPDATE owner_appointment_authorizations SET revoked_at=now()')
        with self.assertRaises(Exception): self.call()
        with self.owner:
            with self.owner.cursor() as c: c.execute("UPDATE owner_appointment_authorizations SET revoked_at=NULL, expires_at=now()")
        with self.assertRaises(Exception): self.call()
        with self.owner:
            with self.owner.cursor() as c: c.execute("UPDATE owner_appointment_authorizations SET expires_at=now()+interval '1 hour'")
        with self.assertRaises(Exception): self.call(end='2026-01-01 10:30Z')
    def test_concurrent_overlap_and_adjacent(self):
        self.grant(); self.grant(appointment=A2,evidence='two')
        barrier=threading.Barrier(2); results=[]; errors=[]
        def worker(a,e):
            c=self.connect('calnode_tenant_a')
            try:
                barrier.wait(timeout=10); results.append(self.call(c,key=e,appointment=a,evidence=e))
            except Exception as exc: errors.append(exc)
            finally: c.close()
        threads=[threading.Thread(target=worker,args=(A,'one')), threading.Thread(target=worker,args=(A2,'two'))]
        for t in threads: t.start()
        for t in threads: t.join(15)
        self.assertFalse(any(t.is_alive() for t in threads)); self.assertEqual(len(results),1); self.assertEqual(len(errors),1)
        loser=A2 if results and self._exists(A) else A
        self.grant(appointment=loser,start='2026-01-01 11:00Z',end='2026-01-01 12:00Z',evidence='adj')
        self.assertEqual(self.call(key='adj',appointment=loser,start='2026-01-01 11:00Z',end='2026-01-01 12:00Z',evidence='adj'),'confirmed')
    def _exists(self, a):
        with self.admin.cursor() as c:
            c.execute('SELECT EXISTS(SELECT 1 FROM crm_appointments WHERE appointment_id=%s)', (a,)); return c.fetchone()[0]
    def test_distinct_tenants_hosts_and_mixed_boundary(self):
        self.grant(); self.call()
        self.grant(appointment=A2,host='other',evidence='other'); self.call(key='other',appointment=A2,host='other',evidence='other')
        self.grant(appointment=A2,tenant=T2,evidence='tenant2'); self.call(self.b,key='tenant2',appointment=A2,tenant=T2,evidence='tenant2')
        with self.assertRaises(Exception):
            with self.admin.cursor() as c: c.execute("INSERT INTO crm_appointments(tenant_id,appointment_id,prospect_id,provider,host_id,event_type_slug) VALUES (%s,gen_random_uuid(),%s,'calnode','host','intro')",(T,P))
        self.admin.rollback()
