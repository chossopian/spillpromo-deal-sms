#!/usr/bin/env python3
"""Webhook server for the SpillPromo Linq SMS service.

Stdlib only (no framework): ThreadingHTTPServer + the handler in
handler.py. Run:

    python3 server.py            # PORT env, default 80; HOST 0.0.0.0

Routes:
  GET  /              human landing page (HTML): the Linq number + how
                      to text it. Machine-readable service info moved
                      to /info (same JSON as / used to return).
  GET  /info          service info JSON (name, snapshot, contacts)
  GET  /healthz       {"ok": true} — Dokploy health check
  POST /webhook/linq  Linq webhook events (Standard Webhooks signed
                      when LINQ_WEBHOOK_SECRET is set; otherwise the
                      signature check is skipped with a warning)

The webhook answers 200 immediately and processes the event in a
daemon thread, because Linq retries deliveries for up to 30 minutes
and the reply itself needs 1-2 API calls back to Linq.

Environment:
  LINQ_API_KEY        Linq Partner API bearer token (required to send)
  LINQ_API_BASE       override, default https://api.linqapp.com/api/partner/v3
  LINQ_WEBHOOK_SECRET webhook signing secret (optional; enables
                      signature verification)
  SNAPSHOT_PATH       override, default data/deals.json next to server.py
  CONTACTS_PATH       override, default data/contacts.json
  PORT                default 80
"""

from __future__ import annotations

import json
import logging
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from contacts import ContactStore, default_store_path
from handler import process_event
from linq_client import send_to_chat
from search_engine import default_snapshot_path, load_snapshot
from webhook_auth import is_verification_enabled, verify_signature

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("spillpromo-linq")

VERSION = "linq-sms-v1"

# Sandbox number shown on the landing page (Linq event sandbox, lives
# until 22 Dec 2026). Displayed as plain text AND as an sms: link so a
# phone tap opens the messaging app.
LINQ_NUMBER_DISPLAY = "+1 (415) 294-6405"
LINQ_NUMBER_SMS_URI = "sms:+14152946405"
LINQ_NUMBER_VALID_UNTIL = "22 December 2026"


def landing_page_html(deals_count: int, fetched_at_wib: str) -> str:
    """Human landing page for GET / (no external dependencies).

    Testers and judges land here from the Shipmas demo link, so the page
    shows the number and exactly what to text. It is honest about the
    demo: the number is a Linq sandbox number, and international SMS
    delivery (e.g. to Indonesia) is flaky — replies are normally instant
    on US numbers.
    """
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SpillPromo Deal SMS — text us for the best deals</title>
<style>
  body {{ font-family: -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; margin: 0; padding: 24px 16px 48px; background: #fafafa; color: #1a1a1a; line-height: 1.5; }}
  main {{ max-width: 560px; margin: 0 auto; }}
  h1 {{ font-size: 28px; margin: 8px 0 4px; }}
  .tagline {{ font-size: 17px; color: #555; margin: 0 0 24px; }}
  .number {{ display: block; text-align: center; font-size: 34px; font-weight: 700; color: #0b5fff; text-decoration: none; background: #fff; border: 2px solid #0b5fff; border-radius: 14px; padding: 18px 12px; margin: 0 0 8px; }}
  .tap {{ text-align: center; color: #666; font-size: 14px; margin: 0 0 28px; }}
  h2 {{ font-size: 19px; margin: 24px 0 8px; }}
  ol {{ margin: 0; padding-left: 22px; }}
  li {{ margin-bottom: 8px; }}
  code {{ background: #eee; border-radius: 6px; padding: 2px 6px; font-size: 15px; }}
  .note {{ background: #fff8e1; border: 1px solid #f0d48a; border-radius: 10px; padding: 12px 14px; font-size: 14px; margin-top: 24px; }}
  footer {{ margin-top: 32px; font-size: 13px; color: #888; text-align: center; }}
</style>
</head>
<body>
<main>
<h1>SpillPromo Deal SMS</h1>
<p class="tagline">Text us for the best deals. Ask for a product and a budget, and we text back matching promos with links.</p>
<a class="number" href="{LINQ_NUMBER_SMS_URI}">{LINQ_NUMBER_DISPLAY}</a>
<p class="tap">Tap the number to start texting.</p>
<h2>How it works</h2>
<ol>
<li>Text the number above from your phone.</li>
<li>Ask for a deal, for example: <code>sunscreen under Rp200.000</code></li>
<li>We reply with matching deals and links. Texting is free.</li>
</ol>
<p class="note">Demo number for the Merry Shipmas hackathon — it works until {LINQ_NUMBER_VALID_UNTIL}. Please note: this is an international SMS line. Replies are normally instant on US numbers; delivery to other countries (for example Indonesia) can be slow or unreliable.</p>
<footer>SpillPromo Deal SMS &middot; {deals_count} deals in the snapshot, fetched {fetched_at_wib} &middot; <a href="https://spillpromo.id">spillpromo.id</a></footer>
</main>
</body>
</html>
"""


class _Client:
    """Adapter so handler.process_event can call send_to_chat."""

    @staticmethod
    def send_to_chat(chat_id, text, override_optout=False):
        return send_to_chat(chat_id, text, override_optout=override_optout)


class State:
    def __init__(self):
        self.deals, self.fetched_at_wib, self.count = load_snapshot(
            os.environ.get("SNAPSHOT_PATH", default_snapshot_path())
        )
        self.store = ContactStore(
            os.environ.get("CONTACTS_PATH", default_store_path())
        )
        self.seen_ids: set = set()
        self.lock = threading.Lock()
        log.info("loaded snapshot: %d deals, fetched %s",
                 self.count, self.fetched_at_wib)
        if not os.environ.get("LINQ_API_KEY"):
            log.warning("LINQ_API_KEY is not set: replies will fail until "
                        "it is set (get it from "
                        "dashboard.linqapp.com/sandbox-signup)")
        if not is_verification_enabled():
            log.warning("LINQ_WEBHOOK_SECRET is not set: webhook "
                        "signature verification is DISABLED")


STATE = State()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # quieter default logging
        log.info("%s %s", self.address_string(), fmt % args)

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, status: int, html: str) -> None:
        body = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/healthz", "/health"):
            self._send_json(200, {"ok": True})
            return
        if self.path == "/":
            # Human landing page (testers/judges). The old JSON service
            # info moved to /info so scripts keep working.
            self._send_html(200, landing_page_html(
                STATE.count, STATE.fetched_at_wib))
            return
        if self.path == "/info":
            self._send_json(200, {
                "service": "spillpromo-linq-sms",
                "version": VERSION,
                "snapshot_deals": STATE.count,
                "snapshot_fetched_at_wib": STATE.fetched_at_wib,
                "contacts": STATE.store.count(),
                "contacts_cap": 100,
                "webhook_signature_verification": is_verification_enabled(),
            })
            return
        self._send_json(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        if self.path.split("?")[0] not in ("/webhook/linq", "/webhook"):
            self._send_json(404, {"ok": False, "error": "not found"})
            return
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        ok, reason = verify_signature(self.headers, raw)
        if not ok:
            log.warning("webhook signature rejected: %s", reason)
            self._send_json(401, {"ok": False, "error": reason})
            return
        try:
            event = json.loads(raw.decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            self._send_json(400, {"ok": False, "error": "invalid JSON"})
            return
        # Ack fast; process in the background (Linq retries otherwise).
        self._send_json(200, {"ok": True})

        def _run():
            try:
                with STATE.lock:
                    seen = STATE.seen_ids
                    result = process_event(
                        event, STATE.deals, STATE.fetched_at_wib,
                        STATE.store, _Client, seen,
                    )
                log.info("webhook %s -> %s",
                         event.get("event_type"), result.get("action"))
            except Exception:
                log.exception("failed processing webhook event")

        threading.Thread(target=_run, daemon=True).start()


def main():
    port = int(os.environ.get("PORT", "80"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    log.info("spillpromo-linq-sms listening on 0.0.0.0:%d", port)
    server.serve_forever()


if __name__ == "__main__":
    main()
