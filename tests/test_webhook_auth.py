"""Tests for webhook signature verification (Standard Webhooks).

The scheme: headers webhook-id / webhook-timestamp /
webhook-signature "v1,<base64 HMAC-SHA256(secret,
"<id>.<timestamp>.<raw body>")>", 5-minute timestamp tolerance.
Verification is OFF unless LINQ_WEBHOOK_SECRET is set.
"""

import base64
import hashlib
import hmac
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from webhook_auth import expected_signature, verify_signature  # noqa: E402

SECRET = "test-webhook-secret"
BODY = b'{"event_type":"message.received"}'


def sign(secret, wid, ts, body):
    sig = expected_signature(secret, wid, ts, body)
    return {"webhook-id": wid, "webhook-timestamp": str(ts),
            "webhook-signature": "v1," + sig}


class TestVerifySignature(unittest.TestCase):
    def setUp(self):
        os.environ["LINQ_WEBHOOK_SECRET"] = SECRET

    def tearDown(self):
        os.environ.pop("LINQ_WEBHOOK_SECRET", None)

    def test_valid_signature_passes(self):
        ts = int(time.time())
        headers = sign(SECRET, "evt-1", ts, BODY)
        ok, reason = verify_signature(headers, BODY, now=float(ts))
        self.assertTrue(ok, reason)

    def test_wrong_secret_fails(self):
        ts = int(time.time())
        headers = sign("wrong-secret", "evt-1", ts, BODY)
        ok, _ = verify_signature(headers, BODY, now=float(ts))
        self.assertFalse(ok)

    def test_tampered_body_fails(self):
        ts = int(time.time())
        headers = sign(SECRET, "evt-1", ts, BODY)
        ok, _ = verify_signature(headers, b'{"event_type":"other"}',
                                 now=float(ts))
        self.assertFalse(ok)

    def test_missing_headers_fail(self):
        ok, _ = verify_signature({}, BODY)
        self.assertFalse(ok)

    def test_expired_timestamp_fails(self):
        ts = int(time.time()) - 3600
        headers = sign(SECRET, "evt-1", ts, BODY)
        ok, _ = verify_signature(headers, BODY)
        self.assertFalse(ok)

    def test_disabled_without_secret(self):
        os.environ.pop("LINQ_WEBHOOK_SECRET", None)
        ok, reason = verify_signature({}, BODY)
        self.assertTrue(ok)
        self.assertIn("disabled", reason)


if __name__ == "__main__":
    unittest.main()
