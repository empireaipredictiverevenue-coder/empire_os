from datetime import datetime, timezone
from unittest.mock import MagicMock

from empire_os.native_scheduling import mutate


def test_mutate_calls_verified_entrypoint_with_exact_interval_and_evidence():
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = ('cancelled',)
    start = datetime(2026, 1, 1, 10, tzinfo=timezone.utc)
    end = datetime(2026, 1, 1, 11, tzinfo=timezone.utc)
    args = ('tenant', 'cancel', 'key', 'appointment', 'prospect', 'host', 'slug', start, end, 'evidence')
    assert mutate(connection, *args) == 'cancelled'
    cursor.execute.assert_called_once_with(
        'SELECT public.native_appointment_apply(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)', args)
    connection.commit.assert_called_once_with()
