"""Rule-based Indonesian query parser for the SpillPromo deal agent.

Turns a chat message like "cari sunscreen budget 200 ribu" into
{"intent": "search", "query": "sunscreen", "max_budget": 200000}.

No LLM, no network, no credentials: deterministic parsing. An ASI:One
LLM can replace this later (ASI1_API_KEY), but the parser is enough for
the hackathon demo and never misreads a number as a guess.

Budget units understood:
  ribu / rb / k  -> x1.000        (200 ribu, 200rb, 200k)
  juta / jt      -> x1.000.000   (1,5 juta, 2 jt)
  Rp prefix or a budget marker (di bawah / maks / budget / harga)
  also counts: Rp200.000, 200.000 (dots = thousand separators)

A bare number with no unit and no marker is NOT a budget, so "30ml"
or "SPF 50" never becomes a budget by accident.
"""

from __future__ import annotations

import re

_MULTIPLIERS = {"ribu": 1_000, "rb": 1_000, "k": 1_000,
                "juta": 1_000_000, "jt": 1_000_000}

# Budget marker words that may precede a bare number.
_MARKER = r"(?:di\s*bawah|dibawah|maks(?:imal)?|maks|budget|harga|kurang\s*dari|diatas|di\s*atas|<|<=)"
_NUMBER = r"(\d+(?:[.,]\d+)?)"
_UNIT = r"(ribu|juta|rb|jt|k)"

_BUDGET_RE = re.compile(
    r"(?P<marker>" + _MARKER + r")?\s*(?P<rp>rp)?\s*(?P<number>" + _NUMBER + r")\s*(?P<unit>" + _UNIT + r")?",
    re.IGNORECASE,
)

_FILLER = {
    "cari", "carikan", "cariin", "carin", "tolong", "dong", "ya", "yang",
    "ada", "nggak", "ga", "gak", "apa", "deal", "promo", "diskon", "murah",
    "terbaik", "buat", "untuk", "saya", "aku", "gue", "mau", "minta",
    "kasih", "lihat", "liat", "tunjukin", "tunjukan", "rekomendasi",
    "spill", "spillpromo", "di", "ke", "dari", "dengan", "dan", "atau",
    "aja", "saja", "dong", "nih", "bang", "kak", "wo", "wowo", "please",
    "please", "harga", "harganya", "budget", "maks", "maksimal", "maksimum",
    "bawah", "atas", "kurang", "sekitar", "kira", "kira-kira", "rp",
}

_GREETINGS = {
    "halo", "hai", "hi", "hello", "hei", "pagi", "selamat pagi",
    "selamat siang", "selamat sore", "selamat malam", "makasih",
    "terima kasih", "thanks", "thank you", "test", "tes", "ping",
}


def _parse_number(raw: str, unit: str | None, has_marker: bool):
    """Return the budget in rupiah, or None if this is not a budget."""
    if unit is None and not has_marker:
        return None
    text = raw.strip()
    if unit is not None:
        # "1,5 juta" / "1.5 juta": comma/dot is a decimal separator.
        try:
            value = float(text.replace(",", "."))
        except ValueError:
            return None
        return int(round(value * _MULTIPLIERS[unit.lower()]))
    # Bare number with a marker: dots are thousand separators ("200.000").
    digits = text.replace(".", "").replace(",", "")
    try:
        return int(digits)
    except ValueError:
        return None


def parse_message(text: str) -> dict:
    """Parse a chat message. Always returns intent/query/max_budget."""
    raw = (text or "").strip()
    low = raw.lower().strip()

    if not low:
        return {"intent": "help", "query": "", "max_budget": None}
    if low in _GREETINGS or low.startswith(("halo ", "hai ", "hi ")):
        return {"intent": "greet", "query": "", "max_budget": None}

    work = low
    max_budget = None

    # Find the first number that qualifies as a budget and cut it out.
    for m in _BUDGET_RE.finditer(low):
        unit = m.group("unit")
        # "Rp" prefix alone is also a budget signal ("Rp200.000").
        has_marker = m.group("marker") is not None or m.group("rp") is not None
        amount = _parse_number(m.group("number"), unit, has_marker)
        if amount is None:
            continue
        # A "50" from "SPF 50" has neither unit nor marker: skipped above.
        max_budget = amount
        work = (low[:m.start()] + " " + low[m.end():]).strip()
        break

    # Drop filler words; keep product + platform words (shopee, etc.).
    words = [w for w in re.split(r"\s+", work) if w and w not in _FILLER]
    # Drop stray "rp" / punctuation leftovers.
    words = [re.sub(r"[^\w\-]", "", w) for w in words]
    words = [w for w in words if w]
    query = " ".join(words)

    if not query and max_budget is None:
        return {"intent": "help", "query": "", "max_budget": None}
    return {"intent": "search", "query": query, "max_budget": max_budget}
