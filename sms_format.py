"""SMS reply formatting for the SpillPromo Linq service.

Hard rules (enforced as code, not advice):

1. FIRST OUTBOUND MESSAGE IN A NEW CHAT MUST NOT CONTAIN LINKS.
   Linq's sandbox rejects link parts and URLs in the text of the
   first outbound message of a new chat. So the first message lists
   deals with prices only — no URLs, no "spillpromo.id" text, nothing
   that looks like a link. Links go in a SEPARATE follow-up message
   sent only after the first message succeeded.
2. has_link() is the guard: every first message is asserted link-free
   in tests, and the handler refuses to send a first message that
   fails the guard (it strips links instead of sending a rejected
   message).
3. Short and honest: max 3 deals per reply, titles truncated, the
   snapshot date is always stated, prices are never altered, and a
   discount of >= 90% carries a visible "cek harga asli" flag (the
   same sanity flag the web and the Fetch.ai agent use).

SMS length: the first message is kept under ~450 characters so it
stays readable as 2-3 SMS segments on the fallback path.
"""

from __future__ import annotations

import re

from search_engine import deal_link, format_rupiah, is_extreme_discount

MAX_DEALS_PER_REPLY = 3
TITLE_CHARS = 34

# Anything that looks like a link: a scheme, www., or a bare domain.
_LINK_RE = re.compile(
    r"https?://|www\.|\b[a-z0-9-]+\.(com|id|co|net|org|app|io|me|xyz|shop)\b",
    re.IGNORECASE,
)


def has_link(text: str) -> bool:
    """True when the text contains anything that looks like a link."""
    return bool(_LINK_RE.search(text or ""))


def _short_title(title: str) -> str:
    t = " ".join((title or "").split())
    if len(t) <= TITLE_CHARS:
        return t
    return t[:TITLE_CHARS].rstrip() + "…"


def _deal_line(i: int, deal: dict) -> str:
    price = format_rupiah(deal.get("discount_price"))
    orig = format_rupiah(deal.get("original_price"))
    pct = deal.get("discount_percentage")
    pct_txt = f"-{round(pct)}%" if pct is not None else ""
    line = f"{i}. {_short_title(deal.get('title'))} — {price} (coret {orig}, {pct_txt})"
    if is_extreme_discount(deal):
        line += " [cek harga asli!]"
    return line


def _snapshot_note(fetched_at_wib) -> str:
    date = (fetched_at_wib or "")[:10]
    return f"Data {date}. Harga bisa berubah, cek di toko." if date else (
        "Harga bisa berubah, cek di toko."
    )


def first_message(query: str, max_budget, deals, fetched_at_wib) -> str:
    """The first outbound message of a chat: deals, NO links at all."""
    budget_txt = ""
    if max_budget is not None:
        budget_txt = f" di bawah {format_rupiah(max_budget)}"
    what = query or "apa saja"
    head = f"SpillPromo — {len(deals)} deal {what}{budget_txt}:"
    lines = [_deal_line(i + 1, d) for i, d in enumerate(deals)]
    body = "\n".join([head] + lines)
    tail = (
        "Link belinya saya kirim di pesan berikut."
        if deals
        else ""
    )
    note = _snapshot_note(fetched_at_wib)
    parts = [body, note]
    if tail:
        parts.append(tail)
    text = "\n".join(parts)
    assert not has_link(text), "first message must not contain a link"
    return text


def links_message(deals) -> str:
    """Follow-up message with the buy links (only after message 1)."""
    lines = ["Link belinya:"]
    for i, d in enumerate(deals):
        lines.append(f"{i + 1}. {deal_link(d)}")
    return "\n".join(lines)


def single_message_with_links(query: str, max_budget, deals, fetched_at_wib) -> str:
    """One combined reply for a RETURNING chat (links already allowed)."""
    text = first_message(query, max_budget, deals, fetched_at_wib)
    # first_message ends with the "link di pesan berikut" line; drop it
    # and append the links directly instead.
    text = text.replace("\nLink belinya saya kirim di pesan berikut.", "")
    return text + "\n" + links_message(deals)


def greet_message() -> str:
    return (
        "Halo! Ini SpillPromo. Kirim pesan kayak "
        "'cari sunscreen budget 200 ribu' dan saya balas deal "
        "terbaiknya. Balas STOP buat berhenti."
    )


def help_message() -> str:
    return (
        "Cara pakai: kirim nama produk + budget, contoh "
        "'cari headset budget 50 ribu' atau 'sunscreen 100 ribu'. "
        "Saya balas 3 deal terbaik + link belinya. "
        "Balas STOP buat berhenti."
    )


def no_results_message(query: str, max_budget, fetched_at_wib) -> str:
    budget_txt = ""
    if max_budget is not None:
        budget_txt = f" di bawah {format_rupiah(max_budget)}"
    date = (fetched_at_wib or "")[:10]
    when = f" di data {date}" if date else ""
    return (
        f"Belum ketemu deal '{query}'{budget_txt}{when}. "
        "Coba kata kunci lebih umum (misal 'sunscreen' saja) "
        "atau naikkan budgetnya."
    )


def optout_confirmation_message() -> str:
    """The single confirmation after an opt-out (sent with
    override_optout=true; see linq_client.send_to_chat)."""
    return (
        "Oke, kamu sudah berhenti dari SpillPromo. "
        "Balas START kapan saja buat lanjut lagi."
    )


def reoptin_message() -> str:
    return (
        "Oke, kamu lanjut lagi! Kirim pesan kayak "
        "'cari sunscreen budget 200 ribu' buat mulai."
    )
