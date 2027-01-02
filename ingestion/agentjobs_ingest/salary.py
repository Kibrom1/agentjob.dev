"""Reads a yearly pay range stated in a posting's text.

For boards that publish no structured salary. A wrong figure is worse than none,
so a range counts only when the words just before it call it salary or pay, both
ends look like a year's pay, and the currency is certain.
"""

from __future__ import annotations

import re

from agentjobs_ingest.locations import US_STATES
from agentjobs_ingest.models import Salary

_SYMBOLS = {"$": "USD", "£": "GBP", "€": "EUR"}
_CODES = "USD|CAD|GBP|EUR|CHF|SGD|AUD|INR|JPY"
_AMOUNT = r"\d{1,3}(?:,\d{3})+(?:\.\d{2})?|\d{2,3}(?:\.\d)?\s?[Kk]"

_RANGE = re.compile(
    # "and" joins the two figures only in "between ... and ...".
    rf"(?P<between>\b[Bb]etween\s+)?"
    rf"(?:(?P<code_before>{_CODES})\s?)?(?P<symbol>[$£€])\s?(?P<low>{_AMOUNT})(?:\s?(?P<code_low>{_CODES})\b)?"
    rf"\s*(?:-|–|—|\bto\b|(?(between)\band\b|(?!)))\s*"
    rf"(?:(?:{_CODES})\s?)?[$£€]?\s?(?P<high>{_AMOUNT})(?![\d,])"
    rf"(?:\s?(?P<code_after>{_CODES})\b)?"
)

_PAY_WORDS = re.compile(r"salary|pay\s+(range|zone|band)|base\s+pay|compensation\s+range", re.IGNORECASE)
# Commission-inclusive figures are not a salary.
_NOT_SALARY = re.compile(r"\bOTE\b|on[-\s]target\s+earnings|total\s+target", re.IGNORECASE)
# How far back to look for the words that say what the range is.
_CONTEXT = 140

_US_PLACE = re.compile(
    r"united states|\bUS\b|\bNYC\b|\bSF\b|san francisco|new york|seattle|austin|mountain view|boston|chicago|"
    r"palo alto|sunnyvale|los angeles|bellevue|"
    r",\s?(CA|NY|WA|TX|MA|IL|CO|DC|VA|MD)\b|"
    rf",\s?(?:{'|'.join(US_STATES)})\b",
    re.IGNORECASE,
)
# Places that write their own dollar as "$".
_OTHER_DOLLAR_PLACE = re.compile(
    r"canada|toronto|vancouver|montr[eé]al|ottawa|australia|sydney|melbourne|singapore|new zealand|auckland",
    re.IGNORECASE,
)


def _dollar_is_usd(location: str) -> bool:
    """A role offered in several places is judged by the first when that one has its own dollar."""
    first = location.split("|")[0]
    return bool(_US_PLACE.search(location)) and not _OTHER_DOLLAR_PLACE.search(first)

_MINIMUM_PLAUSIBLE = 30_000
_MAXIMUM_PLAUSIBLE = 2_000_000


def _number(text: str) -> int:
    text = text.replace(",", "").strip()
    if text[-1] in "Kk":
        return int(float(text[:-1]) * 1000)
    return int(float(text))


def salary_from_text(text: str, location: str) -> Salary | None:
    """The widest range stated in one currency, or None.

    Several ranges are usually one per pay zone. Ranges in different currencies
    cannot be combined, so the first currency stated wins.
    """
    found: list[tuple[str, int, int]] = []
    for match in _RANGE.finditer(text):
        context = text[max(0, match.start() - _CONTEXT) : match.start()]
        if not _PAY_WORDS.search(context) or _NOT_SALARY.search(context):
            continue
        low, high = _number(match["low"]), _number(match["high"])
        if not (_MINIMUM_PLAUSIBLE <= low <= high <= _MAXIMUM_PLAUSIBLE):
            continue
        codes = {match[group] for group in ("code_before", "code_low", "code_after") if match[group]}
        if len(codes) > 1:
            continue
        currency = codes.pop() if codes else None
        if currency is None:
            # A bare "$" is US dollars only for a job in the US.
            if match["symbol"] == "$" and not _dollar_is_usd(location):
                continue
            currency = _SYMBOLS[match["symbol"]]
        found.append((currency, low, high))

    if not found:
        return None
    currency = found[0][0]
    same = [(low, high) for code, low, high in found if code == currency]
    return Salary(minimum=min(low for low, _ in same), maximum=max(high for _, high in same), currency=currency)
