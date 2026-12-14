"""Shared SpillPromo deal-search engine (Python port).

This is a fresh Python implementation of the same search semantics the
Open-build web (~/workspace/shipmas-web-deal-spillpromo/search.js) uses,
so all three Shipmas projects share ONE engine:

- a deal matches when EVERY word of the query appears in the title,
  platform, shop name or category name/slug;
- an optional max budget filters on discount_price;
- default sort is biggest discount percentage first;
- a discount of 90% or more is extreme and gets a visible sanity flag
  (the numbers themselves are never altered).

No network, no credentials, pure functions. Data comes from the snapshot
file produced by fetch_snapshot.py (data/deals.json).
"""

from __future__ import annotations

import json
import os

EXTREME_DISCOUNT_THRESHOLD = 90
DEFAULT_LIMIT = 5


def norm(s) -> str:
    return ("" if s is None else str(s)).lower().strip()


def _haystack(deal: dict) -> str:
    category = deal.get("category") or {}
    parts = [
        deal.get("title"),
        deal.get("platform"),
        deal.get("shop_name"),
        category.get("name"),
        category.get("slug"),
    ]
    return " ".join(p for p in parts if p).lower()


def matches_query(deal: dict, query: str) -> bool:
    q = norm(query)
    if not q:
        return True
    hay = _haystack(deal)
    return all(w in hay for w in q.split())


def matches_budget(deal: dict, max_budget) -> bool:
    if max_budget is None or max_budget == "":
        return True
    try:
        budget = float(max_budget)
    except (TypeError, ValueError):
        return True  # invalid budget = no filter
    if budget != budget or budget in (float("inf"), float("-inf")) or budget < 0:
        return True
    try:
        price = float(deal.get("discount_price"))
    except (TypeError, ValueError):
        return False
    if price != price or price in (float("inf"), float("-inf")):
        return False
    return price <= budget


def _num(value):
    """Finite float or None (missing values always sink to the end)."""
    if value is None or value == "":
        return None
    try:
        n = float(value)
    except (TypeError, ValueError):
        return None
    return n if n == n and n not in (float("inf"), float("-inf")) else None


def sort_deals(deals, sort: str = "discount"):
    ordered = list(deals or [])

    def cmp_key_discount(d):
        n = _num(d.get("discount_percentage"))
        return (0, -n) if n is not None else (1, 0)

    def cmp_key_price_asc(d):
        n = _num(d.get("discount_price"))
        return (0, n) if n is not None else (1, 0)

    def cmp_key_price_desc(d):
        n = _num(d.get("discount_price"))
        return (0, -n) if n is not None else (1, 0)

    if sort == "price-asc":
        ordered.sort(key=cmp_key_price_asc)
    elif sort == "price-desc":
        ordered.sort(key=cmp_key_price_desc)
    else:  # "discount" default
        ordered.sort(key=cmp_key_discount)
    return ordered


def is_extreme_discount(deal: dict) -> bool:
    n = _num(deal.get("discount_percentage"))
    return n is not None and n >= EXTREME_DISCOUNT_THRESHOLD


def format_rupiah(value) -> str:
    n = _num(value)
    if n is None:
        return "-"
    return "Rp" + f"{round(n):,}".replace(",", ".")


def deal_link(deal: dict) -> str:
    return "https://spillpromo.id/go/" + str(deal.get("short_id", ""))


def load_snapshot(path: str):
    """Load a snapshot file. Returns (deals, fetched_at_wib, count)."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return data.get("deals", []), data.get("fetched_at_wib"), len(data.get("deals", []))


def search(deals, query: str = "", max_budget=None, sort: str = "discount",
           limit: int = DEFAULT_LIMIT):
    """Filter + sort + slice. Returns the matching deals (best first)."""
    matched = [
        d for d in (deals or [])
        if matches_query(d, query) and matches_budget(d, max_budget)
    ]
    return sort_deals(matched, sort)[:limit]


def default_snapshot_path() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "data", "deals.json")
