"""Opt-out detection for the SpillPromo Linq SMS service.

Grounded in Linq's public docs (quickstart audit prompt, verified
12 Dec 2026 from https://docs.linqapp.com):

- Keyword opt-out: STOP, UNSUBSCRIBE, OPTOUT, CANCEL, END, QUIT —
  whole message, exact and case-sensitive, EXCEPT "OPT OUT" which
  matches in any casing, spaced, hyphenated or not. A match must
  immediately stop all outbound to that recipient.
- Conversational stop intent ("stop messaging me", "berhenti kirim
  pesan", ...) is the code's job to catch — Linq only blocks the
  exact keywords itself.
- Linq rejects sends to a keyword-opted-out recipient with HTTP 403
  (error code 2024). A 2024 rejection must be honored, never retried.
- A single confirmation telling the recipient they can reply any time
  to resume should be sent with override_optout=true, once per
  opt-out, never in a retry loop.
- Linq clears the OPTED_OUT chat health status as soon as the
  recipient replies again in any chat with you (any inbound that is
  not itself an opt-out keyword), so any non-opt-out inbound clears
  our local flag too.

Indonesian additions (not in Linq's docs, added for the SpillPromo
audience): BERHENTI as a whole-message keyword, plus conversational
phrases like "berhenti kirim pesan", "jangan kirim lagi", "stop kirim".
"""

from __future__ import annotations

import re

# Exact whole-message keywords (case-sensitive), per Linq's docs.
_KEYWORD_EXACT = {"STOP", "STOPALL", "UNSUBSCRIBE", "OPTOUT", "CANCEL", "END", "QUIT"}

# Indonesian whole-message keyword (same treatment as STOP).
_KEYWORD_EXACT_ID = {"BERHENTI"}

# "OPT OUT" matches in any casing, spaced, hyphenated or not.
_OPT_OUT_RE = re.compile(r"^\s*opt[\s\-]*out\s*$", re.IGNORECASE)

# Conversational stop intent (substring match, case-insensitive).
# English phrases from Linq's docs + Indonesian equivalents.
_STOP_INTENT_RES = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"^\s*stop\b",
        r"\bberhenti\b",
        r"stop\s+messaging\s+me",
        r"stop\s+texting\s+me",
        r"don'?t\s+(text|message|send).*",
        r"do\s+not\s+(text|message|send).*",
        r"stop\s+sending\s+me",
        r"berhenti\s+kirim",
        r"jangan\s+kirim",
        r"stop\s+kirim",
        r"berhenti\s+mengirim",
        r"tidak\s+mau\s+.*pesan",
        r"ga\s+mau\s+.*pesan",
        r"hapus\s+nomor",
        r"remove\s+me",
    )
]

# Re-opt-in: a plain START / MULAI, or any normal inbound message.
# (Any non-opt-out inbound clears OPTED_OUT per Linq's docs, so the
# handler treats every normal message as a resume signal.)
_REOPTIN_RE = re.compile(r"^\s*(start|mulai|lanjut|resume)\s*$", re.IGNORECASE)


def is_keyword_optout(text: str) -> bool:
    """True when the whole message is an exact opt-out keyword."""
    raw = (text or "").strip()
    if not raw:
        return False
    if raw in _KEYWORD_EXACT or raw in _KEYWORD_EXACT_ID:
        return True
    return bool(_OPT_OUT_RE.match(raw))


def is_stop_intent(text: str) -> bool:
    """True when the message expresses a conversational stop intent."""
    raw = (text or "").strip()
    if not raw:
        return False
    if is_keyword_optout(raw):
        return True
    return any(rx.search(raw) for rx in _STOP_INTENT_RES)


def is_optout(text: str) -> bool:
    """True for any opt-out: exact keyword or conversational intent."""
    return is_stop_intent(text)


def is_reoptin(text: str) -> bool:
    """True for an explicit resume word (START / MULAI / LANJUT)."""
    return bool(_REOPTIN_RE.match((text or "").strip()))
