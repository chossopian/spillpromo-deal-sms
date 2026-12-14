"""Standard Webhooks signature verification for Linq webhooks.

Linq signs webhooks following the Standard Webhooks convention
(Svix-style; see the "Signature verification" page linked from the
Linq docs): headers

    webhook-id:        <event id>
    webhook-timestamp: <unix seconds>
    webhook-signature: v1,<base64 HMAC-SHA256>

where the signature is computed over the string

    "<webhook-id>.<webhook-timestamp>.<raw request body>"

with the webhook secret as the HMAC key. Multiple signatures may be
space-separated; any valid v1 signature passes.

Behaviour:
- LINQ_WEBHOOK_SECRET unset  -> verification is SKIPPED (the server
  logs a warning at startup). This is the default for local testing.
- Secret set + headers missing/invalid/expired -> 401, event dropped.
- Timestamp tolerance: 5 minutes (replay protection).

Note: this implements the Standard Webhooks convention as documented
by Linq. If a real delivery ever fails verification, check the exact
scheme on the Linq "Signature verification" docs page before
changing code — do not weaken the check to make a delivery pass.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import time

TIMESTAMP_TOLERANCE_SECONDS = 300


def _secret() -> str:
    return os.environ.get("LINQ_WEBHOOK_SECRET", "")


def is_verification_enabled() -> bool:
    return bool(_secret())


def expected_signature(secret: str, webhook_id: str, timestamp: str,
                       raw_body: bytes) -> str:
    signed = f"{webhook_id}.{timestamp}.".encode("utf-8") + raw_body
    digest = hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).digest()
    return base64.b64encode(digest).decode("ascii")


def verify_signature(headers, raw_body: bytes,
                     now: float | None = None) -> tuple[bool, str]:
    """Verify Standard Webhooks headers against the raw body.

    headers: a mapping with case-insensitive lookup (use .get with
    the lower-case names; a dict of raw headers works if keys are
    lower-cased by the caller). Returns (ok, reason).
    """
    secret = _secret()
    if not secret:
        return True, "verification disabled (LINQ_WEBHOOK_SECRET unset)"
    get = lambda name: headers.get(name) or headers.get(name.lower())
    webhook_id = get("webhook-id")
    timestamp = get("webhook-timestamp")
    signature = get("webhook-signature")
    if not webhook_id or not timestamp or not signature:
        return False, "missing webhook signature headers"
    try:
        ts = int(timestamp)
    except (TypeError, ValueError):
        return False, "bad webhook-timestamp"
    now = time.time() if now is None else now
    if abs(now - ts) > TIMESTAMP_TOLERANCE_SECONDS:
        return False, "webhook timestamp outside tolerance"
    expected = expected_signature(secret, webhook_id, timestamp, raw_body)
    for part in str(signature).split():
        if not part.startswith("v1,"):
            continue
        given = part[3:]
        if hmac.compare_digest(given, expected):
            return True, "ok"
    return False, "signature mismatch"
