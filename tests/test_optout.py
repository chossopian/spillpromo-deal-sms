"""Tests for optout detection.

Grounding: Linq's docs (quickstart audit prompt, verified 12 Dec
2026) — keywords STOP, UNSUBSCRIBE, OPTOUT, CANCEL, END, QUIT are
whole-message and exact case-sensitive, EXCEPT "OPT OUT" which
matches in any casing, spaced, hyphenated or not. Conversational
stop intent ("stop messaging me") is the code's job to catch.
Indonesian variants (BERHENTI, "berhenti kirim", ...) are additions
for the SpillPromo audience.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from optout import is_keyword_optout, is_optout, is_reoptin, is_stop_intent  # noqa: E402


class TestKeywordOptout(unittest.TestCase):
    def test_exact_keywords(self):
        for kw in ("STOP", "STOPALL", "UNSUBSCRIBE", "OPTOUT", "CANCEL",
                   "END", "QUIT"):
            self.assertTrue(is_keyword_optout(kw), kw)
            self.assertTrue(is_optout(kw), kw)

    def test_keywords_are_case_sensitive(self):
        # Per Linq's docs the keywords are exact, case-sensitive.
        for kw in ("stop", "Stop", "unsubscribe", "cancel", "end", "quit"):
            self.assertFalse(is_keyword_optout(kw), kw)

    def test_opt_out_variants(self):
        for variant in ("OPT OUT", "opt out", "Opt Out", "OPT-OUT",
                        "opt-out", "optout", "OPTOUT", "  opt out  "):
            self.assertTrue(is_keyword_optout(variant), variant)

    def test_keyword_must_be_whole_message(self):
        self.assertFalse(is_keyword_optout("STOP please"))
        self.assertFalse(is_keyword_optout("please STOP"))
        self.assertFalse(is_keyword_optout("STOPPING"))

    def test_indonesian_keyword(self):
        self.assertTrue(is_keyword_optout("BERHENTI"))
        self.assertTrue(is_optout("BERHENTI"))


class TestStopIntent(unittest.TestCase):
    def test_english_intent(self):
        for text in ("stop messaging me", "Stop texting me",
                     "don't text me again", "do not send me messages",
                     "please stop sending me this"):
            self.assertTrue(is_stop_intent(text), text)
            self.assertTrue(is_optout(text), text)

    def test_indonesian_intent(self):
        for text in ("berhenti kirim pesan", "jangan kirim lagi",
                     "stop kirim promo", "tolong berhenti",
                     "ga mau terima pesan lagi"):
            self.assertTrue(is_stop_intent(text), text)

    def test_normal_messages_are_not_optout(self):
        for text in ("cari sunscreen budget 200 ribu", "halo",
                     "makasih infonya", "cari stopkontak budget 50 ribu"):
            self.assertFalse(is_optout(text), text)


class TestReoptin(unittest.TestCase):
    def test_resume_words(self):
        for text in ("START", "start", "MULAI", "mulai", "lanjut"):
            self.assertTrue(is_reoptin(text), text)

    def test_normal_search_is_not_reoptin_word(self):
        self.assertFalse(is_reoptin("cari sunscreen"))


if __name__ == "__main__":
    unittest.main()
