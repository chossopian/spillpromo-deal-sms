#!/usr/bin/env python3
"""Subscribe the public webhook URL to Linq message events.

Run AFTER the service is deployed and reachable:

    WEBHOOK_TARGET_URL=https://sms.spillpromo.id/webhook/linq \\
        python3 scripts/subscribe_webhook.py

Reads LINQ_API_KEY from the environment (never from a file or chat).
Creates the subscription:

    POST /v3/webhook-subscriptions
    {"target_url": "<url>?version=2026-02-03",
     "subscribed_events": ["message.received", "message.failed"]}

The ?version=2026-02-03 pins the payload format this service parses
(the envelope with data.chat.id / data.parts). message.failed is
included so delivery failures are visible in webhook logs; the
service acks and ignores them.

Prints the subscription JSON on success (it includes the
subscription id — keep it for later list/delete calls).
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

BASE = os.environ.get(
    "LINQ_API_BASE", "https://api.linqapp.com/api/partner/v3"
).rstrip("/")
EVENTS = ["message.received", "message.failed"]


def main() -> int:
    key = os.environ.get("LINQ_API_KEY", "")
    if not key:
        print("LINQ_API_KEY is not set.", file=sys.stderr)
        return 1
    target = os.environ.get("WEBHOOK_TARGET_URL", "")
    if not target:
        print("WEBHOOK_TARGET_URL is not set (e.g. "
              "https://sms.spillpromo.id/webhook/linq).", file=sys.stderr)
        return 1
    if "version=" not in target:
        sep = "&" if "?" in target else "?"
        target = target + sep + "version=2026-02-03"
    payload = json.dumps(
        {"target_url": target, "subscribed_events": EVENTS}
    ).encode("utf-8")
    req = urllib.request.Request(
        BASE + "/webhook-subscriptions",
        data=payload,
        method="POST",
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8")
            print(json.dumps(json.loads(body or "{}"),
                             ensure_ascii=False, indent=2))
            return 0
    except urllib.error.HTTPError as e:
        print(f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')}",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
