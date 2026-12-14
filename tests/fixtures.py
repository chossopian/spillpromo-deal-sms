"""Simulated Linq webhook payloads for tests.

Shapes copied from the official Webhook Events docs
(https://docs.linqapp.com/channel/imessage/guides/webhooks/events/,
verified 12 Dec 2026), webhook_version 2026-02-03:

  envelope: api_version / webhook_version / event_type / event_id /
  created_at / trace_id / partner_id / data
  message.received data: chat{id, is_group, owner_handle,
  health_status{status}}, id, direction, sender_handle{handle,
  is_me}, parts[{type: text, value}], service

Chat ids are stable per scenario so the contact store can be
exercised across events in the same test.
"""

from __future__ import annotations

import copy


def _base(chat_id: str, sender: str, text: str, event_id: str,
          health: str = "HEALTHY", is_group: bool = False,
          is_me: bool = False, direction: str = "inbound"):
    return {
        "api_version": "v3",
        "webhook_version": "2026-02-03",
        "event_type": "message.received",
        "event_id": event_id,
        "created_at": "2026-12-13T00:00:00.000Z",
        "trace_id": "trace-" + event_id,
        "partner_id": "test-partner",
        "data": {
            "chat": {
                "id": chat_id,
                "is_group": is_group,
                "owner_handle": {
                    "handle": "+12025551234",
                    "id": "owner-id",
                    "is_me": True,
                    "service": "iMessage",
                    "status": "active",
                },
                "health_status": {"status": health},
            },
            "id": "msg-" + event_id,
            "direction": direction,
            "sender_handle": {
                "handle": sender,
                "id": "sender-id",
                "is_me": is_me,
                "service": "iMessage",
                "status": "active",
            },
            "parts": [{"type": "text", "value": text}],
            "device_id": "device-1",
            "device_status": "known",
            "sent_at": "2026-12-13T00:00:00.000Z",
            "service": "iMessage",
        },
    }


def inbound(chat_id: str, sender: str, text: str, event_id: str, **kw):
    return _base(chat_id, sender, text, event_id, **kw)


# The three demo queries (same as the Fetch.ai agent E2E).
SUNSCREEN = ("chat-sunscreen", "+6281234567890",
             "cari sunscreen budget 200 ribu", "evt-sunscreen-1")
HEADSET = ("chat-headset", "+6281234567891",
           "cari headset budget 50 ribu", "evt-headset-1")
NO_RESULT = ("chat-jet", "+6281234567892",
             "cari pesawat jet pribadi budget 100 ribu", "evt-jet-1")


def other_event(event_type: str, event_id: str):
    """A non-message.received event (must be acked and ignored)."""
    e = _base("chat-other", "+6281234567899", "x", event_id)
    e["event_type"] = event_type
    return e
