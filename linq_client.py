"""Linq Partner API v3 client (stdlib only).

Endpoints used (verified 12 Dec 2026 from the official quickstart,
https://docs.linqapp.com/channel/imessage/getting-started/quickstart/):

- POST {BASE}/chats/{chat_id}/messages   (docs write the path from
  the partner root as /v3/chats/{chat_id}/messages; BASE already ends
  with /v3, so the code appends only /chats/...)
  {"message": {"parts": [{"type": "text", "value": "..."}]}}
  Reply inside an existing chat. This is the only send path this
  service uses: it is inbound-first, it never starts a conversation.
  NOTE (verified live 14 Dec 2026): the parts MUST sit under a
  "message" key. A top-level "parts" body is rejected by the live API
  with HTTP 400 code 1005 ("at least one message part is required"),
  even though the quickstart's follow-up example shows top-level
  parts. The local smoke stub used to accept the wrong shape; it now
  asserts the "message" wrapper.
- POST {BASE}/messages
  {"to": ["+1..."], "message": {"parts": [...]}} — NOT used here
  (kept as a documented alternative; the service never initiates).

Auth: Authorization: Bearer $LINQ_API_KEY. The key is read from the
environment at call time (never hardcoded, never written to a file).
LINQ_API_BASE overrides the base URL (default
https://api.linqapp.com/api/partner/v3) — used by the test suite to
point at a local stub server instead of the real API.

Opt-out handling (per Linq's docs): sends to a keyword-opted-out
recipient are rejected with HTTP 403, error code 2024. That rejection
is honored, never retried, and the contact is marked opted out. The
single opt-out confirmation message is sent with
override_optout=true, which applies only to that one request.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

DEFAULT_BASE = "https://api.linqapp.com/api/partner/v3"
OPT_OUT_REJECT_CODE = 2024


class LinqNotConfigured(Exception):
    """LINQ_API_KEY is not set in the environment."""


class LinqSendResult:
    def __init__(self, ok: bool, status: int | None, body: dict | None,
                 optout_rejected: bool = False):
        self.ok = ok
        self.status = status
        self.body = body or {}
        self.optout_rejected = optout_rejected

    def __repr__(self):  # pragma: no cover - debugging aid
        return (f"LinqSendResult(ok={self.ok}, status={self.status}, "
                f"optout_rejected={self.optout_rejected})")


def _base() -> str:
    return os.environ.get("LINQ_API_BASE", DEFAULT_BASE).rstrip("/")


def _api_key() -> str:
    key = os.environ.get("LINQ_API_KEY", "")
    if not key:
        raise LinqNotConfigured(
            "LINQ_API_KEY is not set. Get it from "
            "dashboard.linqapp.com/sandbox-signup and set it as an "
            "environment variable; never paste it into chat or a file."
        )
    return key


def _post(path: str, payload: dict, timeout: int = 15) -> LinqSendResult:
    url = _base() + path
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={
            "Authorization": "Bearer " + _api_key(),
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            try:
                body = json.loads(resp.read().decode("utf-8") or "{}")
            except (ValueError, UnicodeDecodeError):
                body = {}
            return LinqSendResult(True, resp.status, body)
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read().decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            body = {}
        code = None
        if isinstance(body, dict):
            code = body.get("code") or (body.get("error") or {}).get("code")
        rejected = e.code == 403 and code == OPT_OUT_REJECT_CODE
        return LinqSendResult(False, e.code, body, optout_rejected=rejected)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return LinqSendResult(False, None, {"error": str(e)})


def send_to_chat(chat_id: str, text: str,
                 override_optout: bool = False) -> LinqSendResult:
    """Send one text message into an existing chat.

    override_optout=True is ONLY for the single opt-out confirmation
    message; it applies to that one request and does not lift the
    block. Every other send passes False.
    """
    payload: dict = {"message": {"parts": [{"type": "text", "value": text}]}}
    if override_optout:
        payload["override_optout"] = True
    return _post(f"/chats/{chat_id}/messages", payload)


def send_new_message(to: str, text: str) -> LinqSendResult:
    """Send to a phone number (new chat). NOT used by the service:
    the sandbox is inbound-first, so this exists only for completeness
    and manual testing scripts."""
    payload = {
        "to": [to],
        "message": {"parts": [{"type": "text", "value": text}]},
    }
    return _post("/messages", payload)
