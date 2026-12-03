import unittest
from datetime import datetime, timezone
from empire_os.native_scheduling import local_instant, available, route_host

class NativeTimeTests(unittest.TestCase):
    def test_dst(self):
        with self.assertRaises(ValueError):
            local_instant(datetime(2026, 3, 8, 2, 30), 'America/New_York')
        with self.assertRaises(ValueError):
            local_instant(datetime(2026, 11, 1, 1, 30), 'America/New_York')
        self.assertEqual((local_instant(datetime(2026, 11, 1, 1, 30), 'America/New_York', 1) -
                          local_instant(datetime(2026, 11, 1, 1, 30), 'America/New_York', 0)).total_seconds(), 3600)

    def test_half_open_and_routing(self):
        a, b, c = [datetime(2026, 1, 1, h, tzinfo=timezone.utc) for h in (9, 10, 11)]
        self.assertTrue(available(b, c, [(a, b)]))
        self.assertFalse(available(a, c, [(a, b)]))
        self.assertEqual(route_host({'b': [], 'a': [(a, b)]}, a, b), 'b')
        with self.assertRaises(ValueError):
            available(datetime(2026, 1, 1), b, [])
