#!/usr/bin/env python3
"""Classify every usable decklist in silver with an archetype rules file.

    python scripts/classify_decklists.py                       # newest rules file
    python scripts/classify_decklists.py config/archetypes/modern-2026-05-18.yml

Writes silver/melee/decklist_archetypes.parquet and prints the archetype
breakdown plus the most common cards among unclassified lists (the next
rules to write). Rerun after every edit of the rules file; it takes seconds.
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from mtgmeta.archetypes import rules as rulesmod
from mtgmeta.archetypes.loader import load_deck_dates, load_main_decks, silver_list_counts
from mtgmeta.cards import scryfall
from mtgmeta.config import Settings
from mtgmeta.silver.melee import silver_root
from mtgmeta.silver.mtgo import silver_root as mtgo_root


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("rules", nargs="?", type=Path,
                    help="one rules file for every list (default: pick per event date)")
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--top", type=int, default=25, help="cards to list for unclassified")
    ap.add_argument("--source", choices=["melee", "mtgo", "all"], default="all")
    args = ap.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    settings = Settings.from_env()
    folder = Path("config/archetypes")
    cards = scryfall.load(settings.data_root) if scryfall.cards_path(settings.data_root).exists() \
        else None
    rc = 0
    for source in (["melee", "mtgo"] if args.source == "all" else [args.source]):
        print(f"=== {source}")
        rc = max(rc, classify_source(source, args, settings, folder, cards))
    return rc


def classify_source(source: str, args, settings, folder: Path, cards) -> int:
    decks = load_main_decks(settings.data_root, fmt="Modern", source=source)
    dates = load_deck_dates(settings.data_root, fmt="Modern", source=source)
    counts = silver_list_counts(settings.data_root, fmt="Modern", source=source)
    if not decks:
        print(f"no {source} lists in silver; nothing to classify")
        print(reconcile_line(source, counts, len(decks), 0))
        return 0

    # Group lists by the rules file that governs their event date.
    groups: dict[Path, dict] = {}
    unmatched = 0
    for did, main in decks.items():
        path = args.rules or rulesmod.rules_for_date(folder, dates.get(did, "9999-12-31"))
        if path is None:
            unmatched += 1
            continue
        groups.setdefault(path, {})[did] = main
    if not groups:
        print(f"no rules file in {folder} applies to any of the {len(decks)} lists "
              "(drafts are skipped); the classifier refuses to write an empty table")
        return 1
    if unmatched:
        print(f"WARNING: {unmatched} lists predate every rules file and were skipped")

    results = []
    for path, group in sorted(groups.items()):
        ruleset = rulesmod.load_rules(path)
        results += rulesmod.classify_all(group, ruleset, cards)
        print(f"rules: {path} ({len(ruleset.rules)} rules) -> {len(group)} lists")
    print(rulesmod.summary(results))
    print(reconcile_line(source, counts, len(decks), len(results)))
    print()
    print(rulesmod.unclassified_report(decks, results, cards, top=args.top))

    if not args.no_write:
        root = (mtgo_root if source == "mtgo" else silver_root)(settings.data_root)
        out = root / "decklist_archetypes.parquet"
        file_of = {did: p.name for p, g in groups.items() for did in g}
        rows = [{
            "decklist_id": r.decklist_id, "archetype": r.archetype, "variant": r.variant,
            "score": r.score, "signature_size": r.signature_size, "colors": r.colors,
            "runner_up": r.runner_up, "runner_up_score": r.runner_up_score,
            "rules_file": file_of[r.decklist_id],
        } for r in results]
        tmp = out.with_suffix(".parquet.tmp")
        pq.write_table(pa.Table.from_pylist(rows), tmp)
        tmp.replace(out)
        print(f"\nwrote {out}")
    return 0


def reconcile_line(source: str, counts: dict[str, int], loaded: int, classified: int) -> str:
    """One line to read against the silver report: every Modern list in the
    source's ``decklists`` table, the usable ones, what the loader handed the
    classifier (keyed by ``decklist_id``, so a repeated id would collapse here),
    and the rows written (unclassified included). ``loaded`` should equal
    ``usable``; anything else is a list silently lost between silver and here."""
    line = (f"{source}: {counts['rows']} rows in silver, {counts['usable']} usable, "
            f"{loaded} loaded, {classified} classified")
    if loaded != counts["usable"]:
        line += f"  <-- {counts['usable'] - loaded} usable lists did not reach the classifier"
    return line


if __name__ == "__main__":
    raise SystemExit(main())
