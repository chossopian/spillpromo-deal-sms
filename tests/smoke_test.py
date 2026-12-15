#!/usr/bin/env python3
"""End-to-end smoke test: real server.py + stub Linq API.

Starts a stub Linq API (records every send) on 127.0.0.1:18099 and
the real webhook server on 127.0.0.1:18081 with LINQ_API_BASE pointed
at the stub, then POSTs a simulated message.received webhook and
checks what the stub received.

No real credentials, no network beyond localhost.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STUB_PORT = 18099
APP_PORT = 18081
STUB_FILE = os.path.join(tempfile.gettempdir(), "linq-stub-calls.json")
CONTACTS_FILE = os.path.join(tempfile.gettempdir(), "linq-smoke-contacts.json")

STUB_CODE = '''
import json, os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CALLS_FILE = os.environ["STUB_CALLS_FILE"]

class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass
    def _ok(self, payload):
        body = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        try:
            calls = json.load(open(CALLS_FILE))
        except Exception:
            calls = []
        calls.append({"path": self.path,
                      "headers": {"Authorization": self.headers.get("Authorization")},
                      "body": json.loads(raw.decode() or "{}")})
        with open(CALLS_FILE, "w") as f:
            json.dump(calls, f)
        if self.path.startswith("/api/partner/v3/webhook-subscriptions"):
            return self._ok({"id": "sub-1", "target_url": "x", "subscribed_events": []})
        return self._ok({"chat_id": "chat-sunscreen",
                         "created_new_chat": False,
                         "message": {"id": "m-stub-1"}})

ThreadingHTTPServer(("127.0.0.1", %d), H).serve_forever()
''' % STUB_PORT

WEBHOOK_PAYLOAD = {
    "api_version": "v3",
    "webhook_version": "2026-02-03",
    "event_type": "message.received",
    "event_id": "evt-smoke-1",
    "created_at": "2026-12-13T00:00:00.000Z",
    "trace_id": "trace-smoke",
    "partner_id": "smoke",
    "data": {
        "chat": {"id": "chat-sunscreen", "is_group": False,
                 "health_status": {"status": "HEALTHY"}},
        "id": "msg-smoke-1",
        "direction": "inbound",
        "sender_handle": {"handle": "+6281234567890", "is_me": False},
        "parts": [{"type": "text", "value": "cari sunscreen budget 200 ribu"}],
        "service": "iMessage",
    },
}


def post(url, payload):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.status, r.read().decode()


def get(url):
    with urllib.request.urlopen(url, timeout=10) as r:
        return r.status, r.read().decode()


def main():
    for f in (STUB_FILE, CONTACTS_FILE):
        try:
            os.remove(f)
        except FileNotFoundError:
            pass
    stub_env = dict(os.environ, STUB_CALLS_FILE=STUB_FILE)
    stub = subprocess.Popen(
        [sys.executable, "-c", STUB_CODE], env=stub_env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    app_env = dict(os.environ,
                   LINQ_API_KEY="smoke-test-key",
                   LINQ_API_BASE=f"http://127.0.0.1:{STUB_PORT}/api/partner/v3",
                   CONTACTS_PATH=CONTACTS_FILE,
                   PORT=str(APP_PORT))
    app = subprocess.Popen(
        [sys.executable, "server.py"], cwd=ROOT, env=app_env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.time() + 15
        while True:
            try:
                s, _ = get(f"http://127.0.0.1:{APP_PORT}/healthz")
                if s == 200:
                    break
            except Exception:
                pass
            if time.time() > deadline:
                print("SMOKE FAIL: server did not start")
                return 1
            time.sleep(0.2)
        s, body = post(f"http://127.0.0.1:{APP_PORT}/webhook/linq",
                       WEBHOOK_PAYLOAD)
        assert s == 200, f"webhook ack status {s}: {body}"
        # Give the background thread time to call the stub API.
        deadline = time.time() + 10
        calls = []
        while time.time() < deadline:
            try:
                calls = json.load(open(STUB_FILE))
            except Exception:
                calls = []
            if len(calls) >= 2:
                break
            time.sleep(0.2)
        print(f"stub received {len(calls)} send(s)")
        for i, c in enumerate(calls):
            # Live API shape (verified 14 Dec 2026): parts sit under a
            # "message" key. A top-level "parts" body is rejected by the
            # live API with HTTP 400 code 1005.
            assert "message" in c["body"], \
                f"FAIL: send {i + 1} has no message wrapper: {c['body']}"
            text = c["body"]["message"]["parts"][0]["value"]
            print(f"--- send {i + 1} -> {c['path']}")
            print(text)
            print()
        assert len(calls) == 2, "expected exactly 2 sends (no-link + links)"
        # Path must be base + /chats/{id}/messages (base already has /v3).
        assert calls[0]["path"] == \
            "/api/partner/v3/chats/chat-sunscreen/messages", calls[0]["path"]
        first = calls[0]["body"]["message"]["parts"][0]["value"]
        second = calls[1]["body"]["message"]["parts"][0]["value"]
        assert "http" not in first and "spillpromo.id" not in first, \
            "FAIL: first message contains a link"
        assert "https://spillpromo.id/go/" in second, \
            "FAIL: follow-up has no links"
        assert calls[0]["headers"]["Authorization"] == "Bearer smoke-test-key"
        s, page = get(f"http://127.0.0.1:{APP_PORT}/")
        assert s == 200, f"landing page status {s}: {page[:200]}"
        # Landing page (15 Dec 2026): GET / is human HTML, not JSON. It
        # must show the Linq sandbox number with a tap-to-text link.
        assert "+1 (415) 294-6405" in page, "landing page has no number"
        assert "sms:+14152946405" in page, "landing page has no sms: link"
        assert "sunscreen under Rp200.000" in page, \
            "landing page has no example query"
        s, info = get(f"http://127.0.0.1:{APP_PORT}/info")
        info = json.loads(info)
        assert info["contacts"] == 1, info
        print("SMOKE OK: first message link-free, follow-up carries links, "
              "auth header sent, contacts=1, landing page shows the number")
        return 0
    finally:
        app.terminate()
        stub.terminate()


if __name__ == "__main__":
    sys.exit(main())
