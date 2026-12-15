"""Tests for the human landing page served at GET / (15 Dec 2026).

The Shipmas demo link points here, so the page must show the Linq
sandbox number and exactly what to text — a tester who got only raw
JSON could not use the service at all.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server import landing_page_html  # noqa: E402


class LandingPageTest(unittest.TestCase):
    def test_shows_number_example_and_honest_note(self):
        html = landing_page_html(50, "2026-12-12 23:30 WIB")
        self.assertIn("+1 (415) 294-6405", html)
        self.assertIn("sms:+14152946405", html)
        self.assertIn("sunscreen under Rp200.000", html)
        self.assertIn("22 December 2026", html)
        # Honest about the flaky international leg: no claim that
        # SMS to Indonesia works.
        self.assertIn("Indonesia", html)
        self.assertNotIn("guaranteed", html.lower())
        # No external dependencies: inline CSS only, no scripts.
        self.assertNotIn("<script", html)
        self.assertNotIn("http://", html.replace("https://spillpromo.id", ""))
        self.assertNotIn("https://", html.replace("https://spillpromo.id", ""))
        # Snapshot facts are rendered.
        self.assertIn("50 deals", html)
        self.assertIn("2026-12-12 23:30 WIB", html)


if __name__ == "__main__":
    unittest.main()
