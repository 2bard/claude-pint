"""Tests for build_site.py. Run with: python3 -m unittest discover -s tools"""
import unittest

import build_site


class AnalyticsTest(unittest.TestCase):
    def test_no_id_adds_nothing(self):
        self.assertEqual(build_site.analytics(""), ("", ""))

    def test_snippets_use_the_id(self):
        head, body = build_site.analytics("GTM-ABC123")
        self.assertIn("'dataLayer','GTM-ABC123'", head)
        self.assertIn("event:'gtm.js'", head)  # without it, GTM's page view triggers don't fire
        self.assertIn("ns.html?id=GTM-ABC123", body)

    def test_rejects_anything_else(self):
        for bad in ("G-ABC123", "GTM-abc", "GTM-1'</script>"):
            with self.subTest(bad), self.assertRaises(ValueError):
                build_site.analytics(bad)


if __name__ == "__main__":
    unittest.main()
