"""Tests for the webhook handler with simulated Linq payloads.

Uses a fake Linq client (records sends, never touches the network)
and a temp contact store. The three demo queries mirror the
Fetch.ai agent E2E: sunscreen budget 200rb, headset budget 50rb,
and a no-result query answered honestly.
"""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from contacts import ContactStore  # noqa: E402
from handler import process_event  # noqa: E402
from linq_client import LinqSendResult  # noqa: E402
from search_engine import load_snapshot  # noqa: E402
from sms_format import has_link  # noqa: E402
from tests.fixtures import HEADSET, NO_RESULT, SUNSCREEN, inbound, other_event  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


class FakeClient:
    """Records sends; returns success unless told to fail."""

    def __init__(self, fail_with=None):
        self.calls = []
        self.fail_with = fail_with  # a LinqSendResult to return instead

    def send_to_chat(self, chat_id, text, override_optout=False):
        self.calls.append({
            "chat_id": chat_id,
            "text": text,
            "override_optout": override_optout,
        })
        if self.fail_with is not None:
            return self.fail_with
        return LinqSendResult(True, 200, {"message": {"id": "m1"}})


class HandlerTestCase(unittest.TestCase):
    def setUp(self):
        self.deals, self.fetched, _ = load_snapshot(
            os.path.join(ROOT, "data", "deals.json"))
        self.tmp = tempfile.TemporaryDirectory()
        self.store = ContactStore(
            os.path.join(self.tmp.name, "contacts.json"))
        self.client = FakeClient()
        self.seen: set = set()

    def tearDown(self):
        self.tmp.cleanup()

    def run_event(self, event):
        return process_event(event, self.deals, self.fetched,
                             self.store, self.client, self.seen)

    # --- the three demo queries --------------------------------------
    def test_sunscreen_new_chat_two_messages_first_has_no_link(self):
        res = self.run_event(inbound(*SUNSCREEN))
        self.assertEqual(res["action"], "search")
        self.assertEqual(len(self.client.calls), 2)
        first, second = self.client.calls
        self.assertFalse(has_link(first["text"]), first["text"])
        self.assertFalse(first["override_optout"])
        self.assertIn("https://spillpromo.id/go/", second["text"])
        self.assertIn("Rp12.000", first["text"])
        self.assertTrue(res["followup_links"])
        rec = self.store.get("chat-sunscreen")
        self.assertTrue(rec["links_allowed"])

    def test_headset_new_chat(self):
        res = self.run_event(inbound(*HEADSET))
        self.assertEqual(res["action"], "search")
        self.assertEqual(len(self.client.calls), 2)
        self.assertFalse(has_link(self.client.calls[0]["text"]))

    def test_no_result_is_honest_single_message(self):
        res = self.run_event(inbound(*NO_RESULT))
        self.assertEqual(res["action"], "no_results")
        self.assertEqual(len(self.client.calls), 1)
        self.assertIn("Belum ketemu", self.client.calls[0]["text"])
        self.assertFalse(has_link(self.client.calls[0]["text"]))

    def test_returning_chat_gets_single_message_with_links(self):
        self.run_event(inbound(*SUNSCREEN))
        self.client.calls.clear()
        res = self.run_event(
            inbound("chat-sunscreen", "+6281234567890",
                    "cari sunscreen budget 200 ribu", "evt-sunscreen-2"))
        self.assertEqual(res["action"], "search")
        self.assertEqual(len(self.client.calls), 1)
        self.assertIn("https://spillpromo.id/go/",
                      self.client.calls[0]["text"])

    # --- greet / help -------------------------------------------------
    def test_greet(self):
        res = self.run_event(
            inbound("chat-hi", "+6281000000001", "halo", "evt-hi-1"))
        self.assertEqual(res["action"], "greet")
        self.assertEqual(len(self.client.calls), 1)
        self.assertFalse(has_link(self.client.calls[0]["text"]))

    # --- opt-out -------------------------------------------------------
    def test_optout_sends_one_confirmation_with_override(self):
        res = self.run_event(
            inbound("chat-stop", "+6281000000002", "STOP", "evt-stop-1"))
        self.assertEqual(res["action"], "optout")
        self.assertEqual(len(self.client.calls), 1)
        self.assertTrue(self.client.calls[0]["override_optout"])
        self.assertIn("berhenti", self.client.calls[0]["text"])
        rec = self.store.get("chat-stop")
        self.assertTrue(rec["opted_out"])

    def test_optout_twice_sends_no_second_confirmation(self):
        self.run_event(
            inbound("chat-stop", "+6281000000002", "STOP", "evt-stop-1"))
        self.client.calls.clear()
        res = self.run_event(
            inbound("chat-stop", "+6281000000002", "STOP", "evt-stop-2"))
        self.assertEqual(res["action"], "optout_already")
        self.assertEqual(len(self.client.calls), 0)

    def test_normal_message_after_optout_resumes(self):
        self.run_event(
            inbound("chat-stop", "+6281000000002", "STOP", "evt-stop-1"))
        self.client.calls.clear()
        res = self.run_event(
            inbound("chat-stop", "+6281000000002",
                    "cari sunscreen budget 200 ribu", "evt-stop-3"))
        self.assertEqual(res["action"], "search")
        self.assertFalse(self.store.get("chat-stop")["opted_out"])
        self.assertEqual(len(self.client.calls), 2)

    def test_conversational_stop_intent(self):
        res = self.run_event(
            inbound("chat-stop2", "+6281000000003",
                    "tolong berhenti kirim pesan", "evt-stop2-1"))
        self.assertEqual(res["action"], "optout")

    def test_optout_rejection_2024_is_honored_not_retried(self):
        rejected = LinqSendResult(False, 403, {"code": 2024},
                                  optout_rejected=True)
        failing = FakeClient(fail_with=rejected)
        res = process_event(inbound(*SUNSCREEN), self.deals, self.fetched,
                            self.store, failing, self.seen)
        self.assertEqual(res["action"], "search_first_failed")
        self.assertTrue(self.store.get("chat-sunscreen")["opted_out"])
        # No follow-up link message after the rejection.
        self.assertEqual(len(failing.calls), 1)

    def test_opted_out_health_status_blocks_until_reply(self):
        # Health says OPTED_OUT but the inbound is a normal message:
        # Linq clears the status on reply, so we process normally.
        res = self.run_event(inbound(
            "chat-health", "+6281000000004",
            "cari sunscreen budget 200 ribu", "evt-health-1",
            health="OPTED_OUT"))
        self.assertEqual(res["action"], "search")

    # --- ignored / dedupe / cap ---------------------------------------
    def test_non_message_events_ignored(self):
        res = self.run_event(other_event("message.delivered", "evt-d-1"))
        self.assertEqual(res["action"], "ignored")
        self.assertEqual(len(self.client.calls), 0)

    def test_duplicate_event_id_ignored(self):
        self.run_event(inbound(*SUNSCREEN))
        calls = len(self.client.calls)
        res = self.run_event(inbound(*SUNSCREEN))  # same event_id
        self.assertEqual(res["action"], "duplicate")
        self.assertEqual(len(self.client.calls), calls)

    def test_group_chat_ignored(self):
        res = self.run_event(inbound(
            "chat-group", "+6281000000005", "cari sunscreen",
            "evt-group-1", is_group=True))
        self.assertEqual(res["action"], "ignored")

    def test_own_message_ignored(self):
        res = self.run_event(inbound(
            "chat-me", "+12025551234", "cari sunscreen",
            "evt-me-1", is_me=True))
        self.assertEqual(res["action"], "ignored")

    def test_contact_cap_100(self):
        for i in range(100):
            self.run_event(inbound(
                f"chat-cap-{i}", f"+62810000{i:04d}",
                "halo", f"evt-cap-{i}"))
        self.assertEqual(self.store.count(), 100)
        res = self.run_event(inbound(
            "chat-cap-100", "+6281000100", "halo", "evt-cap-100"))
        self.assertEqual(res["action"], "cap_hit")


if __name__ == "__main__":
    unittest.main()
