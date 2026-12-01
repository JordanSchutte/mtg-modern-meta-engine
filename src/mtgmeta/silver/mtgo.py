"""Silver tables for MTGO events, from bronze/mtgo.

Tables (``silver/mtgo/``)
-------------------------
events          one row per event: site_name, kind, type, day, entrants, lists published
decklists       one row per published list, with final rank and record
decklist_cards  (decklist_id, section, qty, card) — same shape as Melee's, so the
                archetype classifier and card tools read both sources alike
matches         one row per top-8 bracket match (challenges only): both players,
                both decklist ids, game score, winner. The Swiss rounds are not
                published, so this is the only MTGO match data there is; it
                feeds the matchup matrix (gold) with source = 'mtgo'.

``decklist_id`` is ``mtgo:<site_name>:<loginid>``. A page can publish the same
loginid more than once (a league player with two 5-0 runs in one publication);
the second and later lists get ``:2``, ``:3``, … appended so every published
list is its own row — the first occurrence keeps the plain id, which is the one
the top-8 bracket (``_bracket_matches``) points at. The ``loginid`` column is
always the raw loginid. Players are keyed by MTGO username (``player``), which
is unrelated to Melee usernames.
"""

from __future__ import annotations

import json
import logging
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from mtgmeta.sources.mtgo.fetch import bronze_root
from mtgmeta.sources.mtgo.parse import IncompleteEventError, parse_event

log = logging.getLogger(__name__)
TABLES = ("events", "decklists", "decklist_cards", "matches")


def silver_root(data_root: Path) -> Path:
    return data_root / "silver" / "mtgo"


@dataclass
class MtgoSilver:
    events: list[dict]
    decklists: list[dict]
    decklist_cards: list[dict]
    matches: list[dict]

    def counts(self) -> dict[str, int]:
        return {t: len(getattr(self, t)) for t in TABLES}


def build(data_root: Path) -> MtgoSilver:
    events, decks, cards, matches = [], [], [], []
    for mf in sorted((bronze_root(data_root) / "events").glob("*/manifest.json")):
        manifest = json.loads(mf.read_text(encoding="utf-8"))
        site = mf.parent.name
        if manifest.get("status") != "complete":
            events.append({"site_name": site, "event_id": None, "name": None,
                           "type": None, "kind": manifest.get("kind"), "day": manifest.get("day"),
                           "player_count": None, "decklists": 0, "status": manifest.get("status"),
                           "fetched_at": manifest.get("fetched_at")})
            continue
        try:
            ev = parse_event((mf.parent / "page.html").read_text(encoding="utf-8"), site)
        except (OSError, IncompleteEventError) as exc:
            log.warning("%s: %s", site, exc)
            continue
        events.append({"site_name": site, "event_id": ev.event_id, "name": ev.name,
                       "type": ev.kind, "kind": manifest.get("kind"), "day": ev.day.isoformat(),
                       "player_count": ev.player_count, "decklists": len(ev.decklists),
                       "status": "complete", "fetched_at": manifest.get("fetched_at")})
        seen: Counter[str] = Counter()
        for d in ev.decklists:
            seen[d.loginid] += 1
            did = decklist_id(site, d.loginid, seen[d.loginid])
            decks.append({"decklist_id": did, "site_name": site, "day": ev.day.isoformat(),
                          "loginid": d.loginid, "player": d.player, "rank": d.rank,
                          "wins": d.wins, "losses": d.losses, "format": "Modern",
                          "usable": d.main_count >= 60, "main_count": d.main_count,
                          "side_count": d.side_count})
            for section, lines in (("main", d.main), ("side", d.side)):
                for qty, card in lines:
                    cards.append({"decklist_id": did, "section": section, "qty": qty,
                                  "card": card})
        matches.extend(_bracket_matches(site, ev.day.isoformat(), ev.top8))
    return MtgoSilver(events, decks, cards, matches)


def decklist_id(site: str, loginid: str, occurrence: int = 1) -> str:
    """``mtgo:<site>:<loginid>`` for the first list a loginid has on a page,
    ``mtgo:<site>:<loginid>:<n>`` for its n-th (n >= 2)."""
    base = f"mtgo:{site}:{loginid}"
    return base if occurrence <= 1 else f"{base}:{occurrence}"


def _bracket_matches(site: str, day: str, top8: list[dict]) -> list[dict]:
    """Flatten the published bracket. ``bracket`` is MTGO's index (quarterfinals
    first); a match with fewer than two players or no winner is skipped."""
    out = []
    for i, m in enumerate(top8):
        ps = m.get("players") or []
        if len(ps) != 2:
            continue
        a, b = ps
        winner = next((p for p in ps if p.get("winner")), None)
        if winner is None:
            continue
        out.append({
            "match_id": f"mtgo:{site}:t8:{i}", "site_name": site, "day": day,
            "bracket": m.get("bracket"),
            "loginid_a": str(a["loginid"]), "player_a": a.get("player"),
            "decklist_a": decklist_id(site, str(a["loginid"])),
            "game_wins_a": int(a.get("wins") or 0),
            "loginid_b": str(b["loginid"]), "player_b": b.get("player"),
            "decklist_b": decklist_id(site, str(b["loginid"])),
            "game_wins_b": int(b.get("wins") or 0),
            "winner_loginid": str(winner["loginid"]), "result": "win",
        })
    return out


def write_parquet(build_: MtgoSilver, out_dir: Path) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written = {}
    for table in TABLES:
        rows = getattr(build_, table)
        if not rows:
            continue
        target = out_dir / f"{table}.parquet"
        tmp = out_dir / f"{table}.parquet.tmp"
        pq.write_table(pa.Table.from_pylist(rows), tmp)
        tmp.replace(target)
        written[table] = target
    return written


def unusable_events(build_: MtgoSilver) -> list[dict]:
    """Events with lists the classifier cannot use (``usable = false``, i.e. a main
    deck under 60 cards), newest first. Each row: day, kind, site_name, lists (all
    published for the event), unusable, and ``main_count`` = the most common main
    deck size among the unusable lists — 0 says no cards parsed at all, 59 says
    one card short."""
    by_event: dict[str, list[int]] = {}
    totals: dict[str, int] = {}
    for d in build_.decklists:
        totals[d["site_name"]] = totals.get(d["site_name"], 0) + 1
        if not d["usable"]:
            by_event.setdefault(d["site_name"], []).append(d["main_count"])
    kinds = {e["site_name"]: e for e in build_.events}
    rows = []
    for site, counts in by_event.items():
        ev = kinds.get(site, {})
        rows.append({"day": ev.get("day"), "kind": ev.get("kind"), "site_name": site,
                     "lists": totals[site], "unusable": len(counts),
                     "main_count": Counter(counts).most_common(1)[0][0]})
    rows.sort(key=lambda r: (r["day"] or "", r["site_name"]), reverse=True)
    return rows


def repeat_events(build_: MtgoSilver) -> list[dict]:
    """Events whose page published one loginid more than once, newest first.
    Each row: day, kind, site_name, lists (all published for the event) and
    ``repeats`` = lists beyond the first per loginid (the ones whose
    ``decklist_id`` carries a ``:n`` suffix)."""
    totals: dict[str, int] = {}
    logins: dict[str, set[str]] = {}
    for d in build_.decklists:
        totals[d["site_name"]] = totals.get(d["site_name"], 0) + 1
        logins.setdefault(d["site_name"], set()).add(d.get("loginid", d["decklist_id"]))
    kinds = {e["site_name"]: e for e in build_.events}
    rows = []
    for site, n in totals.items():
        repeats = n - len(logins[site])
        if repeats:
            ev = kinds.get(site, {})
            rows.append({"day": ev.get("day"), "kind": ev.get("kind"), "site_name": site,
                         "lists": n, "repeats": repeats})
    rows.sort(key=lambda r: (r["day"] or "", r["site_name"]), reverse=True)
    return rows


def _repeat_lines(build_: MtgoSilver, max_rows: int) -> list[str]:
    """``rows vs distinct decklist_id`` (must agree: ids are made unique in
    ``build``) and the repeated-loginid stock behind the ``:n`` suffixes."""
    n_rows = len(build_.decklists)
    n_ids = len({d["decklist_id"] for d in build_.decklists})
    rep = repeat_events(build_)
    n_rep = sum(r["repeats"] for r in rep)
    lines = [f"  {n_rows} decklist rows, {n_ids} distinct decklist_id"
             + ("" if n_rows == n_ids else "  <-- MISMATCH: ids collapse in the loader"),
             f"  {n_rep} lists in {len(rep)} events repeat a loginid already on the page "
             "(decklist_id suffixed :2, :3, ...)"]
    if rep:
        lines.append(f"  {'day':<11}{'kind':<22}{'lists':>6}{'repeats':>8}  mtgo event")
        for r in rep[:max_rows]:
            lines.append(f"  {r['day'] or '':<11}{r['kind'] or '':<22}{r['lists']:>6}"
                         f"{r['repeats']:>8}  {r['site_name']}")
        if len(rep) > max_rows:
            lines.append(f"  ... and {len(rep) - max_rows} more events")
    return lines


def report(build_: MtgoSilver, max_unusable_rows: int = 20) -> str:
    by_kind: dict[str, list[int]] = {}
    for e in build_.events:
        if e["status"] == "complete":
            by_kind.setdefault(e["kind"], []).append(e["decklists"])
    lines = ["MTGO events in bronze"]
    lines.append(f"  {'kind':<22}{'events':>7}{'lists':>7}")
    for kind, ns in sorted(by_kind.items()):
        lines.append(f"  {kind:<22}{len(ns):>7}{sum(ns):>7}")
    empty = [e for e in build_.events if e["status"] != "complete"]
    if empty:
        lines.append(f"  {len(empty)} events recorded without lists")
    bad = unusable_events(build_)
    n_lists = sum(r["unusable"] for r in bad)
    lines.append(f"  {n_lists} lists in {len(bad)} events are not usable "
                 "(main deck under 60 cards)")
    if bad:
        lines.append(f"  {'day':<11}{'kind':<22}{'lists':>6}{'unusable':>9}{'main':>5}"
                     "  mtgo event")
        for r in bad[:max_unusable_rows]:
            lines.append(f"  {r['day'] or '':<11}{r['kind'] or '':<22}{r['lists']:>6}"
                         f"{r['unusable']:>9}{r['main_count']:>5}  {r['site_name']}")
        if len(bad) > max_unusable_rows:
            lines.append(f"  ... and {len(bad) - max_unusable_rows} more events")
    lines.extend(_repeat_lines(build_, max_unusable_rows))
    days = sorted(e["day"] for e in build_.events if e.get("day"))
    if days:
        lines.append(f"  {days[0]} .. {days[-1]}")
    return "\n".join(lines)
