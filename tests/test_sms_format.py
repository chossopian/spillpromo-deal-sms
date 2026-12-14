"""Tests for sms_format: the first message must NEVER contain a link.

This is the sandbox rule that shapes the whole service, so it gets
its own explicit test: every first_message() output for every query
shape is asserted link-free by has_link().
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from search_engine import load_snapshot, search  # noqa: E402
from sms_format import (  # noqa: E402
    first_message,
    greet_message,
    has_link,
    help_message,
    links_message,
    no_results_message,
    optout_confirmation_message,
    single_message_with_links,
)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


class TestHasLinkGuard(unittest.TestCase):
    def test_plain_text_has_no_link(self):
        self.assertFalse(has_link("Halo, cari sunscreen ya"))
        self.assertFalse(has_link("Rp12.000 (coret Rp288.000, -96%)"))

    def test_urls_are_links(self):
        self.assertTrue(has_link("https://spillpromo.id/go/abc123"))
        self.assertTrue(has_link("cek di spillpromo.id/go/abc123"))
        self.assertTrue(has_link("www.spillpromo.id"))
        self.assertTrue(has_link("http://example.com/x"))


class TestFirstMessage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.deals, cls.fetched, cls.count = load_snapshot(
            os.path.join(ROOT, "data", "deals.json")
        )

    def test_sunscreen_first_message_has_no_link(self):
        found = search(self.deals, "sunscreen", 200000)
        self.assertEqual(len(found), 4)
        text = first_message("sunscreen", 200000, found, self.fetched)
        self.assertFalse(has_link(text), text)
        self.assertIn("Rp12.000", text)
        self.assertIn("-96%", text)
        self.assertIn("cek harga asli", text)  # extreme-discount flag
        self.assertNotIn("spillpromo.id", text)

    def test_first_message_lists_at_most_3_deals(self):
        found = search(self.deals, "", None)
        text = first_message("apa saja", None, found[:3], self.fetched)
        self.assertFalse(has_link(text))
        numbered = [ln for ln in text.splitlines()
                    if ln[:2] in ("1.", "2.", "3.", "4.")]
        self.assertEqual(len(numbered), 3)

    def test_first_message_states_snapshot_date(self):
        found = search(self.deals, "sunscreen", 200000)
        text = first_message("sunscreen", 200000, found, self.fetched)
        self.assertIn("2026-12-12", text)
        self.assertIn("Harga bisa berubah", text)

    def test_empty_query_falls_back_to_apa_saja(self):
        found = search(self.deals, "", 200000)
        text = first_message("", 200000, found[:3], self.fetched)
        self.assertFalse(has_link(text))
        self.assertIn("apa saja", text)


class TestLinksMessage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.deals, cls.fetched, _ = load_snapshot(
            os.path.join(ROOT, "data", "deals.json")
        )

    def test_links_message_contains_go_links(self):
        found = search(self.deals, "sunscreen", 200000)
        text = links_message(found)
        for d in found:
            self.assertIn(
                "https://spillpromo.id/go/" + d["short_id"], text)

    def test_single_message_with_links_for_returning_chat(self):
        found = search(self.deals, "sunscreen", 200000)
        text = single_message_with_links(
            "sunscreen", 200000, found, self.fetched)
        self.assertIn("https://spillpromo.id/go/", text)
        self.assertNotIn("pesan berikut", text)


class TestOtherMessages(unittest.TestCase):
    def test_greet_help_optout_have_no_links(self):
        for fn in (greet_message, help_message, optout_confirmation_message):
            self.assertFalse(has_link(fn()))

    def test_no_results_is_honest(self):
        text = no_results_message("pesawat jet", 100000, "2026-12-12")
        self.assertFalse(has_link(text))
        self.assertIn("Belum ketemu", text)
        self.assertIn("pesawat jet", text)


if __name__ == "__main__":
    unittest.main()
