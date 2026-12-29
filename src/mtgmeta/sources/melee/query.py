"""Melee *Find Events* search URLs.

The search page keeps its state in a base64url-encoded JSON query, e.g.::

    {"context": 2, "game": "MagicTheGathering", "search": null,
     "filters": ["Modern", "Past"]}

``context`` 2 is the Tournaments tab. ``filters`` holds format names, tag names
(such as ``"Regional Championship [MTG]"``) and date presets (``"Past"``).

The URL keeps them in one list, but since 2026-12-22 the search hub takes them
as two arguments — the date presets, then the tags (#80) — so ``split_filters``
is how discovery hands the same list to the hub.
"""

from __future__ import annotations

import base64
import json
from collections.abc import Sequence

from . import BASE_URL

TOURNAMENTS_CONTEXT = 2

# The date presets the search page offers, URL name -> the name the hub takes;
# everything else in ``filters`` is a format or tag name. The page itself sends
# "Future" for the URL's "Upcoming" (seen in the 2026-12-29 watcher capture, #80);
# "Past" is "Past". These two are the presets this project uses.
DATE_FILTERS = {"Past": "Past", "Upcoming": "Future", "Future": "Future"}


def split_filters(filters: Sequence[str]) -> tuple[list[str], list[str]]:
    """The hub's two filter arguments from the URL's one list, order kept:
    ``(date presets as the hub names them, tags)`` —
    ``["Modern", "Past"]`` -> ``(["Past"], ["Modern"])``,
    ``["Modern", "Upcoming"]`` -> ``(["Future"], ["Modern"])``."""
    dates = [DATE_FILTERS[f] for f in filters if f in DATE_FILTERS]
    tags = [f for f in filters if f not in DATE_FILTERS]
    return dates, tags


def encode_query(
    filters: Sequence[str],
    game: str = "MagicTheGathering",
    search: str | None = None,
    context: int = TOURNAMENTS_CONTEXT,
) -> str:
    payload = {"context": context, "game": game, "search": search, "filters": list(filters)}
    raw = json.dumps(payload, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_query(q: str) -> dict:
    padded = q + "=" * (-len(q) % 4)
    return json.loads(base64.urlsafe_b64decode(padded))


def search_url(filters: Sequence[str], **kwargs) -> str:
    return f"{BASE_URL}/Search?q={encode_query(filters, **kwargs)}"
