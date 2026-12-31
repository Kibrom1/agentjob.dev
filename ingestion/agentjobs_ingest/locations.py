"""One spelling per place.

Boards write the same city several ways ("San Francisco", "San Francisco,
California", "Hybrid - San Francisco"). Anything not recognised is kept as the
board wrote it.
"""

from __future__ import annotations

import re

_SEPARATOR = re.compile(r"\s*(?:\||;)\s*")
# The workplace is stored on its own, so it does not belong in the place.
_HYBRID_PREFIX = re.compile(r"^hybrid\s*[-–—:]\s*", re.IGNORECASE)

US_STATES = {
    "arizona": "AZ", "california": "CA", "colorado": "CO", "florida": "FL", "hawaii": "HI",
    "illinois": "IL", "massachusetts": "MA", "maryland": "MD", "michigan": "MI", "minnesota": "MN",
    "missouri": "MO", "new york": "NY", "north carolina": "NC", "ohio": "OH", "oregon": "OR",
    "pennsylvania": "PA", "texas": "TX", "utah": "UT", "virginia": "VA", "washington": "WA",
}

_ALIASES = {
    "san francisco": "San Francisco, CA",
    "new york": "New York, NY",
    "new york city": "New York, NY",
    "new york city, ny": "New York, NY",
    "nyc": "New York, NY",
    "sf": "San Francisco, CA",
    "washington dc": "Washington, DC",
    "washington, d.c.": "Washington, DC",
    "london": "London, UK",
    "london, united kingdom": "London, UK",
    "dublin": "Dublin, Ireland",
    "dublin, ie": "Dublin, Ireland",
    "amsterdam": "Amsterdam, Netherlands",
    "berlin": "Berlin, Germany",
    "toronto": "Toronto, Canada",
    "vancouver": "Vancouver, Canada",
    "ottawa": "Ottawa, Canada",
}

# Cities that may follow one another in a single comma-separated entry.
_LISTABLE = {"london", "berlin", "san francisco", "new york", "new york city", "austin", "seattle", "sf", "nyc"}


_STATE_CODES = set(US_STATES.values()) | {"DC"}
# "New York, NY, United States" says no more than "New York, NY".
_US_SUFFIX = re.compile(r",\s*(?:united states(?: of america)?|usa?)$", re.IGNORECASE)


def _canonical(part: str) -> str:
    shorter = _US_SUFFIX.sub("", part)
    last = shorter.rpartition(",")[2].strip()
    # Only after a state: in "Remote, US" or "Austin, US" the country is news.
    if shorter != part and "," in shorter and (last.lower() in US_STATES or last in _STATE_CODES):
        part = shorter
    city, comma, region = part.partition(",")
    state = US_STATES.get(region.strip().lower()) if comma else None
    if state:
        part = f"{city.strip()}, {state}"
    return _ALIASES.get(part.lower(), part)


def canonical_location(location: str) -> str:
    places: list[str] = []
    for raw in _SEPARATOR.split(location.strip()):
        part = _HYBRID_PREFIX.sub("", raw.strip())
        if not part:
            continue
        pieces = [piece.strip() for piece in part.split(",")]
        listed = len(pieces) > 1 and all(piece.lower() in _LISTABLE for piece in pieces)
        for place in pieces if listed else [part]:
            canonical = _canonical(place)
            if canonical not in places:
                places.append(canonical)
    return " | ".join(places)
