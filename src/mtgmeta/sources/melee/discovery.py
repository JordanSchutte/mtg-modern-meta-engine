"""Find completed Melee events through the public *Find Events* search.

Melee has no tournament index, but its search page is public. The page talks to
a SignalR hub (``/searchHub``, ASP.NET Core SignalR since late 2026; the jQuery
``$.connection.searchHub`` proxy before that) and gets each page of results back
as JSON. Clicking the page's own "Show more" button proved fragile (start-up
searches supersede clicks, a cookie modal blocks the mouse), so instead we:

1. open the search page once in a headless browser (Playwright), which loads
   the SignalR client and the anti-forgery token, with geolocation denied so
   results are global rather than sorted by distance (if a cookie-consent wall
   holds the scripts back, accept it first);
2. open our own hub connection and invoke ``search`` for page 1, 2, 3, ... with
   the page's own argument order, reading the structured JSON (ID, Name,
   StartDate, Players, StatusDescription, Tags) from ``receiveResponse``.

Results are ordered newest-*created* first, not by when the event was played,
so an old date doesn't mean we've passed the cutoff: paging stops only after
``stop_after_old`` consecutive results dated before ``since``.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from mtgmeta.contracts import ContractError, require

from . import SOURCE
from .http import BROWSER_UA
from .query import search_url, split_filters

log = logging.getLogger(__name__)

TOURNAMENTS_CONTEXT = 2
_REQUIRED_KEYS = ("ID", "Name", "StartDate", "Players", "StatusDescription", "Tags")


@dataclass(frozen=True)
class DiscoveredEvent:
    tournament_id: int
    title: str
    organizer: str | None
    start: datetime
    enrolled_players: int
    ended: bool
    tags: tuple[str, ...]

    def to_json(self) -> dict:
        row = asdict(self)
        row["start"] = self.start.isoformat()
        row["tags"] = list(self.tags)
        return row


def parse_search_results(json_text: str) -> list[DiscoveredEvent]:
    """Parse one page of ``tournamentSearchResults`` JSON."""
    try:
        rows = json.loads(json_text)
    except json.JSONDecodeError as exc:
        raise ContractError(SOURCE, "search results are not JSON", str(exc)) from exc
    require(isinstance(rows, list), SOURCE, "search results are not a JSON list")
    events: list[DiscoveredEvent] = []
    for row in rows:
        missing = [k for k in _REQUIRED_KEYS if k not in row]
        require(not missing, SOURCE, "search result missing fields",
                f"{row.get('ID', '?')}: {missing}")
        start = datetime.fromisoformat(str(row["StartDate"]).replace("Z", "+00:00"))
        if start.tzinfo is None:
            start = start.replace(tzinfo=UTC)
        tags = row.get("TagDescriptions") or row["Tags"] or []
        events.append(
            DiscoveredEvent(
                tournament_id=int(row["ID"]),
                title=str(row["Name"]).strip(),
                organizer=row.get("OrganizationName"),
                start=start,
                enrolled_players=int(row["Players"] or 0),
                ended=row["StatusDescription"] == "Ended",
                tags=tuple(str(t).strip() for t in tags if str(t).strip()),
            )
        )
    return events


def is_finished(ev: DiscoveredEvent, now: datetime, grace: timedelta = timedelta(days=2)) -> bool:
    """Finished = status Ended, or it started more than ``grace`` ago.

    The status isn't always reliable: some completed events (e.g. a 538-player
    Open) never flip to Ended. ``grace`` covers multi-day events in progress.
    """
    return ev.ended or ev.start <= now - grace


def select_events(
    events: Iterable[DiscoveredEvent],
    since: datetime,
    min_players: int,
    now: datetime | None = None,
) -> list[DiscoveredEvent]:
    """Keep finished events on/after ``since`` at or above the player bar.

    The format is already filtered by the search query; the fetch step confirms
    it again from each match's ``Format`` field.
    """
    now = now or datetime.now(UTC)
    keep: dict[int, DiscoveredEvent] = {}
    for ev in events:
        if is_finished(ev, now) and ev.start >= since and ev.enrolled_players >= min_players:
            keep[ev.tournament_id] = ev
    return sorted(keep.values(), key=lambda e: e.start, reverse=True)


def looks_newest_first(events: Sequence[DiscoveredEvent], min_share: float = 0.8) -> bool:
    """Global results come newest-created first, so tournament IDs mostly descend.

    When Melee knows a location it sorts by distance instead, IDs jump around,
    and the stop rule would be meaningless.
    """
    ids = [e.tournament_id for e in events]
    pairs = list(zip(ids, ids[1:], strict=False))
    if len(pairs) < 5:
        return True
    return sum(a > b for a, b in pairs) / len(pairs) >= min_share


def first_known(events: Iterable[DiscoveredEvent], known_ids: frozenset[int]) -> int | None:
    """The first event id that is already known, if any.

    Results are newest-created first, so once a page holds an id we have seen
    before, everything after it was created earlier and is already known too.
    This is the stop rule for incremental scans (the upcoming-events watchlist).
    """
    for ev in events:
        if ev.tournament_id in known_ids:
            return ev.tournament_id
    return None


def should_stop(events: Sequence[DiscoveredEvent], since: datetime, stop_after_old: int) -> bool:
    """True once the last ``stop_after_old`` results are all dated before ``since``."""
    if len(events) < stop_after_old:
        return False
    return all(ev.start < since for ev in events[-stop_after_old:])


@dataclass(frozen=True)
class DiscoveryResult:
    selected: list[DiscoveredEvent]
    scanned: list[DiscoveredEvent]
    stop_reason: str


# Runs before Melee's scripts: forget any saved location and deny geolocation,
# so results are global and newest-first rather than sorted by distance.
# Melee's search page moved from the jQuery SignalR client ($.connection.searchHub)
# to the ASP.NET Core one (window.signalR) in late 2026. Until discovery speaks the
# new protocol, hook the client as it loads: keep every connection the page builds
# and every invoke/send it makes (name + arguments), so the page's own start-up
# search shows us the hub URL, the method and the argument shape.
_CAPTURE_HUB_SCRIPT = """
(() => {
  window.__mmeHub = { built: [], calls: [], received: [], hooked: false };
  const hook = (sr) => {
    if (!sr || !sr.HubConnectionBuilder || sr.__mmeHooked) return;
    sr.__mmeHooked = true; window.__mmeHub.hooked = true;
    const build = sr.HubConnectionBuilder.prototype.build;
    sr.HubConnectionBuilder.prototype.build = function () {
      const conn = build.apply(this, arguments);
      window.__mmeHub.built.push(conn);
      for (const m of ['invoke', 'send', 'stream']) {
        if (typeof conn[m] !== 'function') continue;
        const orig = conn[m].bind(conn);
        conn[m] = (name, ...args) => {
          let a = ''; try { a = JSON.stringify(args).slice(0, 1500); } catch (e) { a = String(e); }
          const rec = { via: m, name, args: a };
          window.__mmeHub.calls.push(rec);
          const p = orig(name, ...args);
          // keep the outcome of the page's own call: a rejection here with our
          // own call also rejected means Melee's client is failing too
          if (p && typeof p.then === 'function') {
            p.then(() => { rec.ok = true; }, (e) => { rec.error = String(e).slice(0, 300); });
          }
          return p;
        };
      }
      if (typeof conn.on === 'function') {
        // what the page's own connection receives (first few, trimmed), so the
        // log shows whether Melee answered its own client
        const on = conn.on.bind(conn);
        conn.on = (name, handler) => on(name, (...args) => {
          if (window.__mmeHub.received.length < 6) {
            let a = '';
            try { a = JSON.stringify(args).slice(0, 1200); } catch (e) { a = String(e); }
            window.__mmeHub.received.push({ name, args: a });
          }
          return handler(...args);
        });
      }
      return conn;
    };
  };
  if (window.signalR) { hook(window.signalR); return; }
  let v;
  Object.defineProperty(window, 'signalR', { configurable: true, enumerable: true,
    get: () => v, set: (x) => { v = x; try { hook(x); } catch (e) {} } });
})();
"""

_HUB_CAPTURE_STATE_JS = """async () => {
  const h = window.__mmeHub || {};
  const conns = (h.built || []).map(c => ({
    url: c.baseUrl || (c.connection && c.connection.baseUrl) || null,
    state: c.state || (c.connection && c.connection.connectionState) || null,
    handlers: Object.keys(c._methods || {}),
  }));
  const out = { hooked: !!h.hooked, connections: conns, calls: h.calls || [],
                received: h.received || [], script: [] };
  const srcs = Array.from(document.scripts).map(s => s.src).filter(u => /Search\\//i.test(u));
  for (const u of srcs.slice(0, 2)) {
    try {
      const text = await (await fetch(u)).text();
      const re = /HubConnectionBuilder|withUrl|\\.invoke\\(|\\.send\\(|\\.on\\(|\\.start\\(/g;
      let m, n = 0;
      while ((m = re.exec(text)) && n < 12) {
        out.script.push(text.slice(Math.max(0, m.index - 120), m.index + 200));
        n += 1;
      }
    } catch (e) { out.script.push('fetch failed: ' + e); }
  }
  return out;
}"""

_NO_LOCATION_SCRIPT = """
try { localStorage.removeItem('flattsware.location'); } catch (e) {}
Object.defineProperty(navigator, 'geolocation', { value: {
  getCurrentPosition: (ok, err) => err && err({ code: 1, PERMISSION_DENIED: 1,
    POSITION_UNAVAILABLE: 2, TIMEOUT: 3, message: 'denied' }),
  watchPosition: () => 0,
  clearWatch: () => {},
}});
"""

# Calls searchHub.search for one page and waits for that request's results.
# Arguments mirror the page's own call: (token, requestId, context, page, game,
# search, location, dateFilters, tagFilters, timeZone, followedOrganizersOnly).
# Until 2026-12-22 the two filter lists were one argument; the server then began
# rejecting the old shape ("Failed to invoke 'Search' due to an error on the
# server"), which is what the hub capture below showed on the first probe (#80).
_FETCH_PAGE_JS = """
async ([pageNo, context, game, dateFilters, tagFilters]) => {
  // Our own connection to the page's hub (ASP.NET Core SignalR, since late 2026),
  // built once per page and reused; the page keeps its own.
  // A rejected promise here must come back as a result, never escape
  // page.evaluate: the caller's retry and diagnostics only run on a result.
  const fail = (stage, e, token) => ({
    error: String(e && e.message || e).slice(0, 500), stage,
    token: !!token, tokenLen: (token || '').length,
  });
  let token = null;
  try {
    if (!window.__mmeConn) {
      const c = new signalR.HubConnectionBuilder().withUrl('/searchHub').build();
      window.__mme = [];
      c.on('receiveResponse', n => window.__mme.push(n));
      await c.start();
      window.__mmeConn = c;
    }
  } catch (e) { return fail('start', e, token); }
  const conn = window.__mmeConn;
  try {
    if (conn.state !== signalR.HubConnectionState.Connected) await conn.start();
  } catch (e) { return fail('start', e, token); }
  const id = String(Date.now());
  token = $('input[name="__RequestVerificationToken"]').val();
  if (!token && window.__mmeHub && window.__mmeHub.calls.length) {
    // the page's own start-up search carried the token as its first argument
    try { token = JSON.parse(window.__mmeHub.calls[0].args)[0]; } catch (e) {}
  }
  try {
    await conn.invoke('search', token, id, context, pageNo, game, null, null,
                      dateFilters, tagFilters,
                      Intl.DateTimeFormat().resolvedOptions().timeZone, false);
  } catch (e) { return fail('invoke', e, token); }
  const deadline = Date.now() + 20000;
  while (Date.now() < deadline) {
    await new Promise(r => setTimeout(r, 250));
    const mine = window.__mme.filter(n => String(n.RequestId) === String(id));
    const res = mine.find(n => n.MessageType === 'tournamentSearchResults'
                               || (n.Type === 2 && n.Data && 'Json' in n.Data));
    if (res) {
      return { code: res.Data.Code, json: res.Data.Json,
               error: res.Data.Error ? String(res.Data.Message) : null };
    }
    const err = mine.find(n => n.Type === 1);
    if (err) return { error: String(err.Data && err.Data.Message || err.Data) };
    if (mine.some(n => n.MessageType === 'searchCompleted' || n.Type === 3)) {
      // finished without a results message: say what did arrive, so the shape
      // of a changed response lands in the log instead of a silent "no events"
      return { code: 404, json: null, unknown: JSON.stringify(mine).slice(0, 2000) };
    }
  }
  return { timeout: true, unknown: JSON.stringify(window.__mme.slice(-5)).slice(0, 2000) };
}
"""

# The page is usable once the core SignalR client and jQuery (for the anti-forgery
# token input) are loaded; discovery opens its own hub connection from there.
_HUB_READY_JS = (
    "() => !!(window.signalR && window.signalR.HubConnectionBuilder && window.$)"
)
_FIRST_HUB_WAIT_MS = 5_000  # long enough for a page without a consent wall
_HUB_WAIT_MS = 30_000
_RETRY_WAIT_MS = 3_000  # between the three tries of one search page
_ACCEPT_ALL = re.compile(r"accept all", re.I)


def _accept_cookie_consent(page) -> bool:
    """Click the consent dialog's "Accept All Cookies" button, if there is one.

    This is the one mouse action the dialog exists for (the old trap was
    clicking "Show more" *behind* it). Returns True if something was clicked.
    """
    for locator in (page.get_by_role("button", name=_ACCEPT_ALL),
                    # exact: the dialog's own prose quotes the button's label
                    page.get_by_text("Accept All Cookies", exact=True)):
        try:
            target = locator.first
            if target.count() and target.is_visible():
                target.click(timeout=5_000)
                return True
        except Exception as exc:  # noqa: BLE001 - a failed click just means "try the next"
            log.info("consent click failed (%s); trying the next match", exc)
    log.info("no cookie-consent button found")
    return False


_PAGE_STATE_JS = """() => {
  const scripts = Array.from(document.scripts);
  const src = s => (s.src || '').split('?')[0].split('/').slice(-2).join('/');
  const gated = scripts.filter(s => s.type && !/javascript|module/i.test(s.type));
  const inline = scripts.filter(s => !s.src).map(s => s.text || '');
  const mentions = re => inline.filter(t => re.test(t)).length;
  return {
    jquery: !!window.$, signalr_jquery: !!(window.$ && $.signalR),
    connection: !!(window.$ && $.connection),
    searchHub: !!(window.$ && $.connection && $.connection.searchHub),
    proxies: (window.$ && $.connection && $.connection.hub && $.connection.hub.proxies)
      ? Object.keys($.connection.hub.proxies) : null,
    signalr_core: !!window.signalR,
    scripts_external: scripts.filter(s => s.src).map(src),
    scripts_gated: gated.map(s => ({type: s.type, src: src(s),
      attrs: Array.from(s.attributes).filter(a => /^data-/.test(a.name))
        .map(a => a.name + '=' + a.value).join(' ')})),
    inline_mentioning_hub: mentions(/searchHub|signalr|\\$\\.connection/i),
    cookies: document.cookie.split(';').map(c => c.trim().split('=')[0]).filter(Boolean),
    dialogs: Array.from(document.querySelectorAll(
        '[role=dialog], .modal.show, .cc-window, #onetrust-banner-sdk'))
      .map(d => (d.id || d.className || d.tagName) + ':'
        + (d.innerText || '').slice(0, 60).replace(/\\s+/g, ' ')),
  };
}"""


def _log_page_state(page) -> dict | None:
    """Log what the page's JS world looks like when the hub never appeared, so
    a run's log says *why* (consent manager still gating scripts, a SignalR
    client we don't know, a dialog still up) without opening the artifact."""
    try:
        state = page.evaluate(_PAGE_STATE_JS)
    except Exception as exc:  # noqa: BLE001 - diagnostics never mask the ContractError
        log.warning("could not read the page state: %s", exc)
        return None
    log.warning("search page state at failure: %s", json.dumps(state, sort_keys=True)[:4000])
    try:
        hub = page.evaluate(_HUB_CAPTURE_STATE_JS)
        log.warning("core SignalR capture at failure: %s", json.dumps(hub)[:12000])
        state["core_signalr"] = hub
    except Exception as exc:  # noqa: BLE001
        log.warning("could not read the core SignalR capture: %s", exc)
    return state


def _save_search_page(page, dump_dir: Path | None) -> Path | None:
    """Keep the markup of a search page whose hub never came up, for diagnosis.

    The watcher uploads ``data/discovery/`` as a run artifact, so the next
    failure hands over the real page (consent-manager scripts, cookie names).
    """
    if dump_dir is None:
        from mtgmeta.config import Settings
        dump_dir = Settings.from_env().data_root / "discovery"
    try:
        dump_dir.mkdir(parents=True, exist_ok=True)
        path = dump_dir / f"search-page-{datetime.now(UTC):%Y%m%dT%H%M%SZ}.html"
        path.write_text(page.content(), encoding="utf-8")
    except Exception as exc:  # noqa: BLE001 - never mask the ContractError that follows
        log.warning("could not save the search page: %s", exc)
        return None
    log.warning("saved the search page to %s", path)
    return path


def discover(
    since: datetime,
    min_players: int = 100,
    filters: Sequence[str] = ("Modern", "Past"),
    game: str = "MagicTheGathering",
    max_pages: int = 300,
    stop_after_old: int = 40,
    page_wait_seconds: float = 2.5,
    headed: bool = True,
    known_ids: frozenset[int] = frozenset(),
    dump_dir: Path | None = None,
) -> DiscoveryResult:
    """Page through Melee's search until past ``since``; return qualifying events.

    ``known_ids``: stop as soon as a page holds one of these ids (incremental
    scans; see ``first_known``). The date rule still applies as well.
    ``dump_dir``: where the search page's HTML is saved if the hub never comes
    up (default ``<DATA_ROOT>/discovery``).
    """
    from playwright.sync_api import TimeoutError as PlaywrightTimeout
    from playwright.sync_api import sync_playwright

    if since.tzinfo is None:
        since = since.replace(tzinfo=UTC)

    url = search_url(filters, game=game)
    log.info("opening %s", url)
    events: list[DiscoveredEvent] = []
    stop_reason = f"reached max_pages ({max_pages})"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=not headed)
        # Headless Chromium announces itself as "HeadlessChrome/..." and Melee's
        # firewall rejects that UA (same filter PoliteClient works around), so
        # present the same browser UA in both modes.
        context = browser.new_context(permissions=[], user_agent=BROWSER_UA)
        context.add_init_script(_NO_LOCATION_SCRIPT)
        context.add_init_script(_CAPTURE_HUB_SCRIPT)
        page = context.new_page()
        page.goto(url, wait_until="domcontentloaded")
        try:
            try:
                page.wait_for_function(_HUB_READY_JS, timeout=_FIRST_HUB_WAIT_MS)
            except PlaywrightTimeout:
                # Since 2026-11-30 a cookie-consent wall holds the page's scripts
                # (and so the hub) back until "Accept All Cookies" is clicked.
                if _accept_cookie_consent(page):
                    log.info("accepted the cookie-consent dialog; waiting for the hub again")
                page.wait_for_function(_HUB_READY_JS, timeout=_HUB_WAIT_MS)
        except PlaywrightTimeout:
            # Say what we actually got: a firewall/challenge page looks very different.
            title = page.title()
            body = page.evaluate("() => (document.body && document.body.innerText) || ''")
            _save_search_page(page, dump_dir)
            _log_page_state(page)
            require(False, SOURCE, "search page never set up its SignalR searchHub",
                    f"{'headless' if not headed else 'headed'} browser got title={title!r}, "
                    f"body starts {body[:200]!r}")
        # Let the page's own start-up search finish; it restarts the hub connection.
        page.wait_for_timeout(max(page_wait_seconds, 3.0) * 1000)

        for page_no in range(1, max_pages + 1):
            result = None
            for attempt in range(1, 4):
                result = page.evaluate(_FETCH_PAGE_JS, [page_no, TOURNAMENTS_CONTEXT, game,
                                                        *split_filters(filters)])
                if result.get("code") == 404:
                    break  # past the last page: "No tournaments found." (not an error)
                if not result.get("timeout") and not result.get("error"):
                    break
                log.info("page %d attempt %d: %s; retrying", page_no, attempt, result)
                page.wait_for_timeout(_RETRY_WAIT_MS)
            if page_no == 1 and result.get("unknown") and not result.get("json"):
                # the hub finished page 1 without a results message we recognise: a
                # changed response shape must fail loudly, never read as "no events"
                raise ContractError(SOURCE, "search hub answered in an unknown shape",
                                    f"page 1 messages: {result['unknown']}")
            if result.get("code") == 404:
                # Past the last page. Melee answers this with Error=true and
                # "No tournaments found.", so it is checked before the error
                # branch: a 404 is an answer, not a failure.
                stop_reason = f"no more results after {page_no - 1} pages"
                break
            if result.get("timeout") or result.get("error"):
                # Checked before the "no json" stop below: a failed call has no
                # json either, and must never read as "no more results". Say what
                # the page itself did (its own search call, what it got back) and
                # keep the markup, so the run log diagnoses a changed hub
                # signature without anyone opening a browser (#80).
                _log_page_state(page)
                _save_search_page(page, dump_dir)
                raise ContractError(SOURCE, "search hub gave no results",
                                    f"page {page_no}: {result}")
            if not result.get("json"):
                stop_reason = f"no more results after {page_no - 1} pages"
                break

            batch = parse_search_results(result["json"])
            if not batch:
                stop_reason = f"empty page {page_no}"
                break
            events.extend(batch)
            seen_before = first_known(batch, known_ids)
            if seen_before is not None:
                stop_reason = f"reached already-known event {seen_before} after {page_no} pages"
                break
            if page_no == 3:  # 24 results: enough to judge the ordering
                require(looks_newest_first(events), SOURCE,
                        "search results aren't newest-first (location sort applied?)",
                        f"first ids: {[e.tournament_id for e in events[:10]]}")
            if should_stop(events, since, stop_after_old):
                tail = events[-stop_after_old:]
                lo, hi = min(e.start for e in tail), max(e.start for e in tail)
                stop_reason = (
                    f"passed the cutoff after {page_no} pages: last {stop_after_old} results "
                    f"dated {lo:%Y-%m-%d}..{hi:%Y-%m-%d}"
                )
                break
            page.wait_for_timeout(page_wait_seconds * 1000)  # be gentle between pages
        browser.close()

    log.info("%s", stop_reason)
    log.info("scanned %d search results", len(events))
    return DiscoveryResult(
        selected=select_events(events, since, min_players),
        scanned=events,
        stop_reason=stop_reason,
    )
