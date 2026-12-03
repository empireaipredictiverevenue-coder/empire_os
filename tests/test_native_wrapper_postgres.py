from test_native_authority_postgres import Authority, T, A, P, S, F


class WrapperAuthority(Authority):
    def call_wrapper(self, action='book', key='one', subject='actor-a', start=S, end=F, tenant=T):
        conn = self.db('native_wrapper_writer')
        try:
            with conn, conn.cursor() as c:
                c.execute('SELECT public.native_appointment_resolve_apply(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',
                          (tenant, subject, action, key, A, P, 'host', 'intro', start, end))
                return c.fetchone()[0]
        finally:
            conn.close()

    def test_exact_grant_and_cancellation_target(self):
        with self.assertRaises(Exception): self.call_wrapper()
        self.grant()
        with self.assertRaises(Exception): self.call_wrapper(subject='actor-other')
        with self.assertRaises(Exception): self.call_wrapper(tenant='00000000-0000-0000-0000-000000000002')
        self.assertEqual(self.call_wrapper(), 'confirmed')
        self.grant('cancel', 'old', '2026-01-01 09:00Z', '2026-01-01 10:00Z')
        with self.assertRaises(Exception): self.call_wrapper('cancel', 'cancel', start=None, end=None)
        self.grant('cancel', 'current')
        self.assertEqual(self.call_wrapper('cancel', 'cancel', start=None, end=None), 'cancelled')

    def test_cancel_replay_and_conflicts(self):
        self.grant()
        self.assertEqual(self.call_wrapper(), 'confirmed')
        with self.assertRaises(Exception):
            self.call_wrapper(end='2026-01-01 10:30Z')
        self.grant('cancel', 'cancel')
        self.assertEqual(self.call_wrapper('cancel', 'cancel', start=None, end=None), 'cancelled')
        self.grant('cancel', 'duplicate')
        self.assertEqual(self.call_wrapper('cancel', 'cancel', start=None, end=None), 'cancelled')
        with self.assertRaises(Exception):
            self.call_wrapper('cancel', 'cancel', start=S, end=F)
        with self.assertRaises(Exception):
            self.call_wrapper('book', 'cancel')
        with self.assertRaises(Exception):
            self.call_wrapper('cancel', 'new-key', start=None, end=None)
        with self.issuer, self.issuer.cursor() as c:
            c.execute("UPDATE native_owner_grants SET revoked_at=now() WHERE evidence_ref='cancel'")
        with self.assertRaises(Exception):
            self.call_wrapper('cancel', 'cancel', start=None, end=None)

    def test_ambiguity_and_direct_apply_denied(self):
        self.grant(); self.grant(evidence='duplicate')
        with self.assertRaises(Exception): self.call_wrapper()
        conn = self.db('native_wrapper_writer')
        try:
            with self.assertRaises(Exception):
                with conn.cursor() as c:
                    c.execute('SELECT public.native_appointment_apply(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',
                              (T,'book','one',A,P,'host','intro',S,F,'one'))
        finally:
            conn.rollback(); conn.close()

    def test_reader_membership_is_denied(self):
        self.grant()
        with self.admin, self.admin.cursor() as c:
            c.execute('GRANT empiredb_tenant_reader TO native_wrapper_writer')
        try:
            with self.assertRaises(Exception): self.call_wrapper()
        finally:
            with self.admin, self.admin.cursor() as c:
                c.execute('REVOKE empiredb_tenant_reader FROM native_wrapper_writer')
