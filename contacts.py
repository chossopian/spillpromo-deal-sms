"""Contact store for the SpillPromo Linq SMS service.

One record per chat (keyed by Linq chat_id). Persisted as a JSON file
next to the server so a restart keeps the first-message / opt-out
state. For the hackathon this is enough; a production service would
use a real database.

Fields per chat:
  sender_handle   E.164 handle of the other participant (if known)
  first_seen      ISO timestamp of the first inbound message
  last_seen       ISO timestamp of the last inbound message
  messages_in     count of inbound messages seen
  messages_out    count of outbound messages sent
  links_allowed   True once we have successfully sent at least one
                  outbound message in this chat (the sandbox rule:
                  the FIRST outbound message in a NEW chat must not
                  contain links; after that, links are allowed)
  opted_out       True after an opt-out until the contact messages
                  again with a non-opt-out message (Linq clears
                  OPTED_OUT on any such inbound reply)

Sandbox cap: max 100 unique contacts. A new chat arriving when the
store already holds 100 contacts is recorded as rejected (cap_hit)
and gets no reply — Linq would not accept a 101st contact anyway.
"""

from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone

MAX_CONTACTS = 100


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ContactStore:
    """Thread-safe JSON-backed contact store."""

    def __init__(self, path: str):
        self.path = path
        self._lock = threading.Lock()
        self._data: dict = {"contacts": {}, "cap_hits": 0}
        self._load()

    def _load(self) -> None:
        try:
            with open(self.path, encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict) and isinstance(
                loaded.get("contacts"), dict
            ):
                self._data = loaded
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            self._data = {"contacts": {}, "cap_hits": 0}

    def _save_locked(self) -> None:
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self._data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    def get(self, chat_id: str):
        with self._lock:
            return self._data["contacts"].get(chat_id)

    def count(self) -> int:
        with self._lock:
            return len(self._data["contacts"])

    def cap_hits(self) -> int:
        with self._lock:
            return self._data.get("cap_hits", 0)

    def ensure(self, chat_id: str, sender_handle: str | None = None):
        """Return (record, is_new, cap_hit).

        Creates the record for a new chat unless the 100-contact cap
        is already reached; then cap_hit is True and no record is made.
        """
        with self._lock:
            rec = self._data["contacts"].get(chat_id)
            if rec is not None:
                return rec, False, False
            if len(self._data["contacts"]) >= MAX_CONTACTS:
                self._data["cap_hits"] = self._data.get("cap_hits", 0) + 1
                self._save_locked()
                return None, False, True
            now = _now_iso()
            rec = {
                "sender_handle": sender_handle,
                "first_seen": now,
                "last_seen": now,
                "messages_in": 0,
                "messages_out": 0,
                "links_allowed": False,
                "opted_out": False,
                "opted_out_at": None,
            }
            self._data["contacts"][chat_id] = rec
            self._save_locked()
            return rec, True, False

    def touch_inbound(self, chat_id: str) -> None:
        with self._lock:
            rec = self._data["contacts"].get(chat_id)
            if rec is None:
                return
            rec["last_seen"] = _now_iso()
            rec["messages_in"] = rec.get("messages_in", 0) + 1
            self._save_locked()

    def mark_sent(self, chat_id: str) -> None:
        """Record a successful outbound send; enables links afterwards."""
        with self._lock:
            rec = self._data["contacts"].get(chat_id)
            if rec is None:
                return
            rec["messages_out"] = rec.get("messages_out", 0) + 1
            rec["links_allowed"] = True
            self._save_locked()

    def mark_opted_out(self, chat_id: str) -> None:
        with self._lock:
            rec = self._data["contacts"].get(chat_id)
            if rec is None:
                return
            rec["opted_out"] = True
            rec["opted_out_at"] = _now_iso()
            self._save_locked()

    def clear_opted_out(self, chat_id: str) -> None:
        with self._lock:
            rec = self._data["contacts"].get(chat_id)
            if rec is None:
                return
            rec["opted_out"] = False
            rec["opted_out_at"] = None
            self._save_locked()


def default_store_path() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(here, "data", "contacts.json")
