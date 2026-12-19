"""MCP server: the project's tables as tools for Claude Code / Claude Desktop.

Run over stdio::

    python -m mtgmeta.mcp.server            # DATA_ROOT from .env (default ./data)

Refresh the tables first (``rclone copy r2:mtgmeta-bronze/silver data/silver``
and ``.../gold data/gold``); the server reads local Parquet only. Register it
in ``.mcp.json`` (Claude Code) or Claude Desktop's config — see README.
"""

from __future__ import annotations

import functools

import duckdb
from mcp.server.mcpserver import MCPServer

from mtgmeta.config import Settings
from mtgmeta.mcp import queries as q


def safe(fn):
    """Turn a missing table or a bad name into a readable error, not a stack trace."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except duckdb.CatalogException as exc:
            return {"error": f"table not available under DATA_ROOT={_root}: {exc}. "
                             "Refresh with: rclone copy r2:mtgmeta-bronze/silver data/silver && "
                             "rclone copy r2:mtgmeta-bronze/gold data/gold"}
        except (ValueError, duckdb.Error) as exc:
            return {"error": str(exc)}
    return wrapper

server = MCPServer(
    "mtg-modern-meta",
    instructions=(
        "Tables from the MTG Modern meta engine: Melee tournament matches, decklists, "
        "archetype classification and the matchup matrix, pooled per format period. "
        "Win rates are shrunk toward 50% by 10 pseudo-matches; always report sample "
        "sizes. Archetype names match loosely ('blink' -> 'Blink')."
    ),
)
_root = Settings.from_env().data_root


@server.tool()
@safe
def coverage(days: int = 30) -> dict:
    """Events ingested in the last N days: Modern Swiss matches, how many have both
    decklists known, empty lists, refresh checks; plus the flags — events whose lists
    never published (Melee: no usable lists or < 10% of players after 3 days; MTGO:
    fetched empty), MTGO lists in silver the classifier cannot use (main deck under 60
    cards: mtgo_unusable_lists / mtgo_unusable_events) and the last paper event with
    >= 150 classified lists and how many days ago ('paper went dark'). Use for 'how
    much data do we have / what's missing'."""
    return q.coverage(_root, days)


@server.tool()
@safe
def failed_events() -> dict:
    """Watchlist events that were too small or had no rounds, and bronze events with no
    complete version. Use for 'what did we miss / what broke'."""
    return q.failed_events(_root)


@server.tool()
@safe
def meta_share(period: str | None = None, top: int = 25) -> list[dict]:
    """Archetypes by share of the field with win rate vs the field and position (share-
    weighted matchup win rate). period = rules period start like '2026-05-18'; default latest."""
    return q.meta_share(_root, period, top)


@server.tool()
@safe
def matchup(archetype: str, opponent: str, period: str | None = None) -> dict:
    """One matchup: shrunk and raw match win rate, 90% interval, game win rate, sample size."""
    return q.matchup(_root, archetype, opponent, period)


@server.tool()
@safe
def matrix(period: str | None = None, top: int = 12, min_matches: int = 20) -> dict:
    """The matchup grid for the top archetypes by share: grid[row][column] = row's shrunk
    win rate vs column, or null under min_matches."""
    return q.matrix(_root, period, top, min_matches)


@server.tool()
@safe
def archetype_cards(archetype: str, period: str | None = None, section: str = "main",
                    variant: str | None = None) -> dict:
    """MTGGoldfish-style card breakdown of an archetype with core / package / slot tags
    and the flex budget (60 minus core copies). section: main or side. variant narrows to
    one build (the result lists the archetype's variants); without it a multi-build
    archetype shows each shell as packages."""
    return q.archetype_cards(_root, archetype, period, section, variant)


@server.tool()
@safe
def card_usage(card: str, period: str | None = None) -> list[dict]:
    """Which archetypes play a card, share of their lists and average copies."""
    return q.card_presence_by_archetype(_root, card, period)


@server.tool()
@safe
def archetypes(period: str | None = None) -> list[str]:
    """Archetype names in a period, by share."""
    return q.list_archetypes(_root, period)


@server.tool()
@safe
def forecast(top: int = 15) -> dict:
    """Next weekend's forecast paper field (from Melee + MTGO history, model chosen by
    backtest), each archetype's expected win rate against it, and track_record: the latest
    past forecast scored out of sample against its real paper weekend (null until one
    has been scored)."""
    return q.forecast(_root, top)


@server.tool()
@safe
def recommend(min_coverage: float = 0.6, min_matches: int = 100, top: int = 5) -> dict:
    """What to play next weekend: best expected win rate against the forecast field,
    among archetypes with enough matchup data; also underplayed but well-positioned decks.
    Each row carries favored_up_to: the share of the field at which the deck's edge is gone
    if every extra player on it is matched by one switching to a deck that beats it."""
    return q.recommend(_root, min_coverage, min_matches, top)


@server.tool()
@safe
def brief() -> dict:
    """The latest weekly meta brief as markdown: forecast field and model, track record of
    past forecasts, movers vs last week, best-positioned and underplayed decks, matchup
    swings, data notes."""
    return q.brief(_root)


@server.tool()
@safe
def run_sql(sql: str, limit: int = 200) -> dict:
    """Read-only SQL over Melee tables (events, matches, decklists, decklist_cards, players,
    decklist_archetypes, imputations), MTGO tables (mtgo_events, mtgo_decklists,
    mtgo_decklist_cards, mtgo_decklist_archetypes, mtgo_matches), cards, matchups,
    archetype_summary, field_forecast, position_forecast, forecast_backtest,
    forecast_history (every field forecast on record, one target_week per run week),
    forecast_scores (each recorded forecast scored out of sample against its paper week:
    log_loss/tvd beside baseline_log_loss/baseline_tvd of "same as last paper week").
    Rows capped by limit."""
    return q.run_sql(_root, sql, limit)


def main() -> None:
    server.run("stdio")


if __name__ == "__main__":
    main()
