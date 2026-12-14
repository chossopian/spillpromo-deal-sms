"""Tests for the JSON contact store (cap 100, links flag, opt-out)."""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from contacts import MAX_CONTACTS, ContactStore  # noqa: E402


class TestContactStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "contacts.json")
        self.store = ContactStore(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_ensure_new_and_existing(self):
        rec, is_new, cap = self.store.ensure("c1", "+6281")
        self.assertTrue(is_new)
        self.assertFalse(cap)
        self.assertFalse(rec["links_allowed"])
        rec2, is_new2, _ = self.store.ensure("c1")
        self.assertFalse(is_new2)
        self.assertIs(rec, rec2)

    def test_mark_sent_enables_links(self):
        self.store.ensure("c1")
        self.store.mark_sent("c1")
        self.assertTrue(self.store.get("c1")["links_allowed"])
        self.assertEqual(self.store.get("c1")["messages_out"], 1)

    def test_optout_round_trip(self):
        self.store.ensure("c1")
        self.store.mark_opted_out("c1")
        self.assertTrue(self.store.get("c1")["opted_out"])
        self.store.clear_opted_out("c1")
        self.assertFalse(self.store.get("c1")["opted_out"])

    def test_cap_100(self):
        self.assertEqual(MAX_CONTACTS, 100)
        for i in range(100):
            _, _, cap = self.store.ensure(f"c{i}")
            self.assertFalse(cap)
        _, _, cap = self.store.ensure("c100")
        self.assertTrue(cap)
        self.assertEqual(self.store.count(), 100)
        self.assertEqual(self.store.cap_hits(), 1)

    def test_persists_across_instances(self):
        self.store.ensure("c1", "+6281")
        self.store.mark_sent("c1")
        other = ContactStore(self.path)
        self.assertTrue(other.get("c1")["links_allowed"])
        self.assertEqual(other.get("c1")["sender_handle"], "+6281")

    def test_corrupt_file_starts_empty(self):
        with open(self.path, "w", encoding="utf-8") as f:
            f.write("{not json")
        store = ContactStore(self.path)
        self.assertEqual(store.count(), 0)


if __name__ == "__main__":
    unittest.main()
