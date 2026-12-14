"""Inbound webhook handler for the SpillPromo Linq SMS service.

Processes one Linq webhook event (2026-02-03 envelope, with a
tolerant fallback for the 2025-01-01 shape):

    {"event_type": "message.received", "event_id": "...",
     "data": {"chat": {"id": ..., "is_group": ..., "health_status":
     {"status": "HEALTHY"}}, "direction": "inbound",
     "sender_handle": {"handle": "+1...", "is_me": false},
     "parts": [{"type": "text", "value": "..."}]}}

Rules enforced here (not in the docs, in code):

- Inbound-first only: the service never initiates a conversation.
  It only replies to message.received events.
- Group chats are ignored (1:1 only).
- Own messages (is_me) are ignored.
- Opt-out (see optout.py): keyword or conversational stop intent
  marks the contact opted out and sends exactly ONE confirmation
  with override_optout=true. A 403/2024 rejection is honored, never
  retried. Any later non-opt-out inbound clears the flag (Linq
  clears OPTED_OUT when the recipient replies again).
- Chat health_status OPTED_OUT gates sends the same way.
- First outbound message in a NEW chat contains NO links
  (sandbox rule). The reply is split: message 1 (deals, no links),
  then message 2 (links) only after message 1 succeeds. Once a chat
  has received one outbound message, later replies may carry links
  in a single message.
- Contact cap: 100 unique chats (sandbox limit). A 101st chat is
  recorded as a cap hit and gets no reply.
- Event dedupe: event_id is remembered (bounded in-memory set) so
  Linq retries (up to 30 min) never double-reply.
"""

from __future__ import annotations

import logging

from contacts import ContactStore
from linq_client import LinqSendResult
from optout import is_optout, is_reoptin
from parse import parse_message
from search_engine import search
from sms_format import (
    first_message,
    greet_message,
    help_message,
    links_message,
    no_results_message,
    optout_confirmation_message,
    reoptin_message,
    single_message_with_links,
)

log = logging.getLogger("spillpromo-linq")

MAX_SEEN_EVENTS = 1000


def extract_text(data: dict) -> str:
    """Text of a message from its parts (both payload versions)."""
    msg = data.get("message") or data
    parts = msg.get("parts") or []
    texts = [
        p.get("value", "")
        for p in parts
        if isinstance(p, dict) and p.get("type") == "text"
    ]
    return "\n".join(t for t in texts if t).strip()


def extract_event(event: dict):
    """Return (event_type, event_id, data) from a webhook envelope."""
    if not isinstance(event, dict):
        return None, None, {}
    event_type = event.get("event_type") or event.get("type")
    event_id = event.get("event_id") or event.get("id")
    data = event.get("data") or {}
    if not isinstance(data, dict):
        data = {}
    return event_type, event_id, data


def extract_chat(data: dict):
    """Return (chat_id, is_group, health_status, sender_handle, is_me)."""
    chat = data.get("chat") or {}
    chat_id = chat.get("id") or data.get("chat_id") or ""
    is_group = bool(chat.get("is_group") or data.get("is_group"))
    health = chat.get("health_status") or {}
    health_status = health.get("status") or data.get("health_status") or ""
    sender = data.get("sender_handle") or {}
    handle = sender.get("handle") or data.get("from") or ""
    is_me = bool(sender.get("is_me") or data.get("is_from_me"))
    return chat_id, is_group, health_status, handle, is_me


def process_event(event: dict, deals, fetched_at_wib, store: ContactStore,
                  client, seen_ids: set) -> dict:
    """Process one webhook event. Returns a result dict for logging.

    `client` must expose send_to_chat(chat_id, text,
    override_optout=False) -> LinqSendResult (see linq_client).
    """
    event_type, event_id, data = extract_event(event)
    if event_id:
        if event_id in seen_ids:
            return {"action": "duplicate", "event_id": event_id}
        seen_ids.add(event_id)
        while len(seen_ids) > MAX_SEEN_EVENTS:
            seen_ids.pop()
    if event_type != "message.received":
        return {"action": "ignored", "event_type": event_type}
    if (data.get("direction") or "inbound") != "inbound":
        return {"action": "ignored", "reason": "not inbound"}

    chat_id, is_group, health_status, handle, is_me = extract_chat(data)
    if is_group:
        return {"action": "ignored", "reason": "group chat"}
    if is_me:
        return {"action": "ignored", "reason": "own message"}
    if not chat_id:
        return {"action": "ignored", "reason": "no chat_id"}

    text = extract_text(data)
    rec, _is_new, cap_hit = store.ensure(chat_id, handle)
    if cap_hit:
        log.warning("contact cap hit, chat %s ignored", chat_id)
        return {"action": "cap_hit", "chat_id": chat_id}
    store.touch_inbound(chat_id)

    health_opted_out = str(health_status).upper() == "OPTED_OUT"
    locally_opted_out = bool(rec.get("opted_out"))

    # --- opt-out path -------------------------------------------------
    if is_optout(text):
        if locally_opted_out or health_opted_out:
            # Already opted out: no second confirmation, ever.
            return {"action": "optout_already", "chat_id": chat_id}
        store.mark_opted_out(chat_id)
        res = client.send_to_chat(
            chat_id, optout_confirmation_message(), override_optout=True
        )
        if res.optout_rejected:
            log.warning("opt-out confirmation rejected 2024, chat %s", chat_id)
        return {"action": "optout", "chat_id": chat_id,
                "sent": res.ok, "status": res.status}

    # Any normal inbound clears the opt-out state (Linq clears
    # OPTED_OUT as soon as the recipient replies again).
    if locally_opted_out or health_opted_out:
        store.clear_opted_out(chat_id)
        rec = store.get(chat_id) or rec

    # --- send helper --------------------------------------------------
    def _send(text_out: str, override: bool = False) -> LinqSendResult:
        res = client.send_to_chat(chat_id, text_out, override_optout=override)
        if res.optout_rejected:
            store.mark_opted_out(chat_id)
            log.warning("send rejected 2024, chat %s marked opted out", chat_id)
        elif res.ok:
            store.mark_sent(chat_id)
        return res

    # --- explicit resume word ----------------------------------------
    if is_reoptin(text):
        res = _send(reoptin_message())
        return {"action": "reoptin", "chat_id": chat_id,
                "sent": res.ok, "status": res.status}

    # --- parse + answer ----------------------------------------------
    parsed = parse_message(text)
    intent = parsed["intent"]
    if intent == "greet":
        res = _send(greet_message())
        return {"action": "greet", "chat_id": chat_id,
                "sent": res.ok, "status": res.status}
    if intent == "help" or not text:
        res = _send(help_message())
        return {"action": "help", "chat_id": chat_id,
                "sent": res.ok, "status": res.status}

    found = search(deals, parsed["query"], parsed["max_budget"])
    if not found:
        res = _send(no_results_message(
            parsed["query"], parsed["max_budget"], fetched_at_wib))
        return {"action": "no_results", "chat_id": chat_id,
                "query": parsed["query"], "sent": res.ok,
                "status": res.status}

    links_allowed = bool(rec.get("links_allowed"))
    if links_allowed:
        res = _send(single_message_with_links(
            parsed["query"], parsed["max_budget"], found, fetched_at_wib))
        return {"action": "search", "chat_id": chat_id,
                "query": parsed["query"], "deals": len(found),
                "sent": res.ok, "status": res.status}

    # New chat: message 1 has NO links; links follow as message 2,
    # only after message 1 succeeds.
    res1 = _send(first_message(
        parsed["query"], parsed["max_budget"], found, fetched_at_wib))
    if not res1.ok:
        return {"action": "search_first_failed", "chat_id": chat_id,
                "query": parsed["query"], "status": res1.status}
    res2 = _send(links_message(found))
    return {"action": "search", "chat_id": chat_id,
            "query": parsed["query"], "deals": len(found),
            "sent": res2.ok, "status": res2.status,
            "followup_links": True}
