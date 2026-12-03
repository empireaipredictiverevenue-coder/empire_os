import asyncio
import unittest
from unittest.mock import Mock, MagicMock, patch

try:
    from fastapi import FastAPI
    import httpx
    from empire_os.revenue_crm_api import create_revenue_crm_router, AuthenticatedRevenueCrmRead
    from empire_os.revenue_crm_transport import PostgresRevenueCrmRepository
    from empire_os.native_appointment_integration import NativeAppointmentGrant
    AVAILABLE = True
except ImportError:
    AVAILABLE = False

T = '00000000-0000-0000-0000-000000000001'
P = '00000000-0000-0000-0000-000000000002'
A = '00000000-0000-0000-0000-000000000003'
T2 = '00000000-0000-0000-0000-000000000005'

@unittest.skipUnless(AVAILABLE, 'FastAPI and owner application dependencies required')
class NativeApiTests(unittest.TestCase):
    def setUp(self):
        self.repo = PostgresRevenueCrmRepository('unused', tenant_id=T)
        self.access = AuthenticatedRevenueCrmRead(T, self.repo)
        self.connection = MagicMock()
        cursor = self.connection.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = ['confirmed']
        self.connect = Mock(return_value=self.connection)
        self.command = dict(action='book', key='one', appointment_id=A, prospect_id=P,
                            host='host', event_type='intro',
                            start='2026-01-01T10:00:00Z', end='2026-01-01T11:00:00Z')
    def client(self, read=None, authority=None):
        app = FastAPI()
        app.include_router(create_revenue_crm_router(resolve_authenticated_read=read,
            resolve_native_appointment_authority=authority))
        class Client:
            def post(self, path, json):
                async def request():
                    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
                        return await client.post(path, json=json)
                async def inline(func, *args, **kwargs):
                    return func(*args, **kwargs)
                with patch('fastapi.routing.run_in_threadpool', inline):
                    return asyncio.run(request())
        return Client()
    def grant(self, tenant=T):
        return NativeAppointmentGrant(tenant, A, P, 'host', 'intro', 'owner-evidence', self.connect, 'actor-a')
    def test_default_and_reader_only_have_no_route(self):
        self.assertEqual(self.client().post('/v1/revenue-crm/appointments/native', json=self.command).status_code, 404)
        self.assertEqual(self.client(lambda r: self.access).post('/v1/revenue-crm/appointments/native', json=self.command).status_code, 404)
        self.connect.assert_not_called()
    def test_anonymous_and_wrong_tenant_do_not_write(self):
        resolver = Mock(return_value=self.grant())
        client = self.client(lambda r: None, resolver)
        self.assertEqual(client.post('/v1/revenue-crm/appointments/native', json=self.command).status_code, 401)
        resolver.assert_not_called()
        client = self.client(lambda r: self.access, lambda r, c: self.grant(T2))
        self.assertEqual(client.post('/v1/revenue-crm/appointments/native', json=self.command).status_code, 503)
        self.connect.assert_not_called()
    def test_authorized_lifecycle_and_reject_caller_authority(self):
        client = self.client(lambda r: self.access, lambda r, c: self.grant())
        for action in ('book', 'reschedule', 'cancel'):
            command = dict(self.command, action=action, key=action)
            if action == 'cancel': command.update(start=None, end=None)
            self.assertEqual(client.post('/v1/revenue-crm/appointments/native', json=command).status_code, 200)
        self.assertEqual(self.connect.call_count, 3)
        self.assertEqual(self.connection.commit.call_count, 3)
        self.assertEqual(client.post('/v1/revenue-crm/appointments/native', json=dict(self.command, tenant_id=T, consent=True)).status_code, 422)

class SchedulingAgentHandoffTests(unittest.TestCase):
    def test_requires_callable_authority(self):
        from empire_os.agents.scheduling_agent import SchedulingAgent
        with self.assertRaises(ValueError):
            SchedulingAgent.submit_native_appointment(None, None, {'action': 'book'})

    def test_hands_command_to_authority_and_propagates_result_and_failure(self):
        from empire_os.agents.scheduling_agent import SchedulingAgent
        command = {'action': 'book'}
        submit = Mock(return_value='confirmed')
        self.assertEqual(SchedulingAgent.submit_native_appointment(None, submit, command), 'confirmed')
        submit.assert_called_once_with(command)
        submit.side_effect = RuntimeError('denied')
        with self.assertRaisesRegex(RuntimeError, 'denied'):
            SchedulingAgent.submit_native_appointment(None, submit, command)
