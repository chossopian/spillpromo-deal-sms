#!/usr/bin/env python3
"""Webhook server for the SpillPromo Linq SMS service.

Stdlib only (no framework): ThreadingHTTPServer + the handler in
handler.py. Run:

    python3 server.py            # PORT env, default 80; HOST 0.0.0.0

Routes:
  GET  /              service info (name, snapshot, contacts)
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

    def do_GET(self):
        if self.path in ("/healthz", "/health"):
            self._send_json(200, {"ok": True})
            return
        if self.path in ("/", "/info"):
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
