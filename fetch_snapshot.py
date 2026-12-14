#!/usr/bin/env python3
"""Fetch a fresh snapshot of live SpillPromo deals into data/deals.json.

My own script (same sanctioned mechanism as the web project):
auth reuses the stored custom.spillpromo connector credential via the
existing helper (dynamic_credentials surrogate). This script contains NO
credentials and prints NO credentials. Run from the project root:

    python3 fetch_snapshot.py [--limit N]

The snapshot is labelled with fetched_at so the agent can say honestly
that it is a snapshot, not a live feed.
"""
import importlib.util
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

HELPER = "/home/hatch/workspace/custom-connectors/custom.legacy-spillpromo/bin/spillpromo.py"
BASE = "https://spillpromo.id"

KEEP = (
    "short_id", "slug", "title", "platform", "shop_name", "category",
    "original_price", "discount_price", "discount_percentage",
    "image_url", "published_at", "expires_at", "promo_url",
)


def load_helper():
    spec = importlib.util.spec_from_file_location("spillpromo_helper", HELPER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    limit = 50
    if "--limit" in sys.argv:
        limit = int(sys.argv[sys.argv.index("--limit") + 1])
    helper = load_helper()
    url = f"{BASE}/api/deals?limit={limit}"
    req = helper.authed_request(url)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = helper.read_json_response(resp)
            status = resp.status
    except urllib.error.HTTPError as e:
        print(json.dumps({"ok": False, "http_status": e.code}, ensure_ascii=False))
        return 1
    if not body.get("ok"):
        print(json.dumps({"ok": False, "http_status": status, "body": body}, ensure_ascii=False))
        return 1
    deals = []
    for d in body.get("deals", []):
        deals.append({k: d.get(k) for k in KEEP})
    out = {
        "source": "https://spillpromo.id/api/deals",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "fetched_at_wib": datetime.now(timezone.utc).astimezone().isoformat(),
        "count": len(deals),
        "note": "Snapshot deal asli SpillPromo. Bukan feed live.",
        "deals": deals,
    }
    root = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(root, "data", "deals.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps({"ok": True, "count": len(deals), "path": path}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
