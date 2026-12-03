import unittest
from dataclasses import replace

import importlib.util
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location("native_branded_links", Path(__file__).parents[2] / "empire_os/analytics/native_branded_links.py")
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
ApprovedLink, BrandedLinkRegistry = module.ApprovedLink, module.BrandedLinkRegistry


class NativeLinkTests(unittest.TestCase):
    def setUp(self):
        self.link = ApprovedLink('123e4567-e89b-42d3-a456-426614174000', 'empire-ai.co.uk',
                                 'go.empire-ai.co.uk', 'summer', 'https://example.com/path?x=1',
                                 'campaign1', 'proof1')

    def test_exact_scoped_resolution(self):
        registry = BrandedLinkRegistry([self.link])
        args = dict(verified_tenant_id=self.link.tenant_id, verified_property_key=self.link.property_key,
                    verified_host=self.link.host, slug=self.link.slug)
        self.assertEqual(registry.resolve(**args), self.link)
        for field, value in [('verified_tenant_id', '123e4567-e89b-42d3-a456-426614174001'),
                             ('verified_host', 'evil.example'), ('slug', 'other'),
                             ('verified_property_key', 'other')]:
            self.assertIsNone(registry.resolve(**{**args, field: value}))

    def test_rejects_malformed_destinations_and_duplicate(self):
        for url in ('http://example.com', 'https://user@example.com', 'https://example.com\\@evil.com',
                    'https://example.com\r\nLocation: https://evil.com', 'https://example.com:bad',
                    'https://EXAMPLE.com', 'https://example.com:0'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                BrandedLinkRegistry([replace(self.link, destination=url)])
        with self.assertRaises(ValueError):
            BrandedLinkRegistry([self.link, self.link])
