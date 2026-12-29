"""Runs the real Playwright discovery loop against a fake Melee search page.

The fake page reproduces what matters about the real one: a jQuery SignalR
``searchHub`` whose ``search`` call answers asynchronously through
``receiveResponse`` (searchStarted, tournamentSearchResults, searchCompleted),
paging by page number, newest-created first. Skipped when no Chromium is
available (e.g. a machine that hasn't run ``playwright install chromium``).
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest

playwright = pytest.importorskip("playwright.sync_api")

from mtgmeta.contracts import ContractError  # noqa: E402
from mtgmeta.sources.melee import discovery  # noqa: E402

TOTAL_PAGES = 12  # 96 events, newest first, one every 2 days going back


def _events_json() -> list[dict]:
    start = datetime(2026, 10, 20, tzinfo=UTC)
    rows = []
    for i in range(TOTAL_PAGES * 8):
        rows.append({
            "ID": 500000 - i,
            "Name": f"Event {i}",
            "StartDate": (start - timedelta(days=2 * i)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "Players": 150 if i % 5 == 0 else 12,
            "StatusDescription": "Ended",
            "Tags": ["Modern"],
            "TagDescriptions": ["Modern", "Magic: The Gathering"],
            "OrganizationName": "Org",
        })
    return rows


# The hub set-up script, shared by the plain page and the consent-wall page.
# ``__ROWS__`` is replaced with the events JSON.
HUB_SCRIPT = """
const ROWS = __ROWS__;
window.$ = function (sel) { return { val: () => 'tok' }; };
// The ASP.NET Core SignalR client, as the page has loaded it since late 2026.
window.signalR = {
  HubConnectionState: { Connected: 'Connected', Disconnected: 'Disconnected' },
  HubConnectionBuilder: class {
    withUrl(u) { this.url = u; return this; }
    withAutomaticReconnect() { return this; }
    build() {
      const handlers = {};
      const conn = {
        baseUrl: this.url, state: 'Disconnected',
        on(name, fn) { (handlers[name] = handlers[name] || []).push(fn); },
        async start() { this.state = 'Connected'; },
        async invoke(method, token, id, ctx, page, game, q, loc, dates, tags, tz, fol) {
          // the 11-argument shape the server has required since 2026-12-22 (#80)
          if (method !== 'search' || this.baseUrl !== '/searchHub') throw new Error('bad call');
          if (token !== 'tok') throw new Error('bad token');
          if (arguments.length !== 12 || !Array.isArray(dates) || !Array.isArray(tags)
              || dates.some(d => d !== 'Past' && d !== 'Future') || tags.includes('Past')
              || typeof tz !== 'string' || fol !== false)
            throw new Error("Failed to invoke 'Search' due to an error on the server.");
          const send = (msg, data, type) => setTimeout(() => (handlers.receiveResponse || [])
            .forEach(h => h({ RequestId: String(id), Type: type, MessageType: msg,
                              Data: data })), 50);
          send('searchStarted', {}, 0);
          const rows = ROWS.slice((page - 1) * 8, page * 8);
          if (rows.length) send('tournamentSearchResults',
                                { Code: 200, Json: JSON.stringify(rows) }, 2);
          else send('tournamentSearchResults',  // as Melee really answers the end
                    { Code: 404, Json: null, Error: true,
                      Message: '[[[No tournaments found.]]]' }, 2);
          send('searchCompleted', {}, 3);
        },
      };
      return conn;
    }
  },
};
// the page's own start-up search, as the real page does it
(new signalR.HubConnectionBuilder).withUrl('/searchHub').withAutomaticReconnect().build()
  .start().then(() => {});"""

FAKE_PAGE = """<!doctype html><html><body>
<input name="__RequestVerificationToken" value="tok">
<script>__HUB__</script></body></html>"""

# What Melee has served since 2026-11-30: a consent dialog that holds the page's
# scripts back until "Accept All Cookies" is clicked. The prose quotes the
# button's label, as the real dialog does.
CONSENT_PAGE = """<!doctype html><html><body>
<input name="__RequestVerificationToken" value="tok">
<div role="dialog" id="consent">
  <h2>Your Privacy Matters</h2>
  <p>When you click on "Accept All Cookies," you consent to Melee.gg saving cookies.</p>
  <button id="settings">Cookie Preferences</button>
  <button id="accept">Accept All Cookies</button>
</div>
<script>
document.getElementById('accept').addEventListener('click', () => {
  document.getElementById('consent').remove();
  const s = document.createElement('script');
  s.textContent = __HUB_JSON__;
  document.body.appendChild(s);
});
</script></body></html>"""

# What the watcher met from 2026-12-22 (#80): the hub comes up, the page's own
# start-up search works, but *our* ``search`` call is rejected by the server
# ("Failed to invoke 'Search' due to an error on the server"). The fake page's
# own client calls the method with one options object, so the capture has a
# different argument shape to show.
REJECTING_HUB = """
window.$ = function (sel) { return { val: () => 'tok' }; };
window.signalR = {
  HubConnectionState: { Connected: 'Connected', Disconnected: 'Disconnected' },
  HubConnectionBuilder: class {
    withUrl(u) { this.url = u; return this; }
    build() {
      const handlers = {};
      return {
        baseUrl: this.url, state: 'Disconnected',
        on(name, fn) { (handlers[name] = handlers[name] || []).push(fn); },
        async start() { this.state = 'Connected'; },
        async invoke(method, ...args) {
          if (args.length === 1 && typeof args[0] === 'object') {
            setTimeout(() => (handlers.receiveResponse || []).forEach(
              h => h({ RequestId: args[0].requestId, Type: 2,
                       MessageType: 'tournamentSearchResults',
                       Data: { Code: 200, Json: '[]' } })), 20);
            return;
          }
          throw new Error("Failed to invoke 'Search' due to an error on the server.");
        },
      };
    }
  },
};
const own = new signalR.HubConnectionBuilder().withUrl('/searchHub').build();
own.on('receiveResponse', () => {});
own.start().then(() => own.invoke('search', { token: 'tok', requestId: 'r1', page: 1,
                                             filters: ['Modern', 'Past'] }));"""

REJECTING_PAGE = """<!doctype html><html><body>
<input name="__RequestVerificationToken" value="tok">
<script>__HUB__</script></body></html>""".replace("__HUB__", REJECTING_HUB)

# A page that never sets up the hub at all.
DEAD_PAGE = """<!doctype html><html><head><title>Find Events</title></head>
<body><p>Something else entirely</p></body></html>"""


def _hub() -> str:
    return HUB_SCRIPT.replace("__ROWS__", json.dumps(_events_json()))


def _page(template: str) -> str:
    return template.replace("__HUB_JSON__", json.dumps(_hub())).replace("__HUB__", _hub())


def _serve(monkeypatch, html: str) -> None:
    """Route melee.gg to ``html`` and use whatever Chromium is installed."""
    from playwright.sync_api import sync_playwright as real_sync_playwright

    class Wrapped:
        def __enter__(self):
            self._cm = real_sync_playwright()
            pw = self._cm.__enter__()
            real_launch = pw.chromium.launch

            def launch(**kw):
                import glob
                exes = glob.glob("/opt/pw-browsers/chromium-*/chrome-linux*/chrome")
                if exes:
                    kw.setdefault("executable_path", exes[0])
                browser = real_launch(**kw)
                real_new_context = browser.new_context

                def new_context(**ckw):
                    ctx = real_new_context(**ckw)
                    ctx.route("https://melee.gg/**",
                              lambda r: r.fulfill(body=html, content_type="text/html"))
                    return ctx

                browser.new_context = new_context
                return browser

            pw.chromium.launch = launch
            return pw

        def __exit__(self, *exc):
            return self._cm.__exit__(*exc)

    monkeypatch.setattr("playwright.sync_api.sync_playwright", lambda: Wrapped())


@pytest.fixture
def fake_melee(monkeypatch):
    _serve(monkeypatch, _page(FAKE_PAGE))


@pytest.fixture
def short_waits(monkeypatch):
    """Keep the hub waits short so the failure path doesn't take 35 s."""
    monkeypatch.setattr(discovery, "_FIRST_HUB_WAIT_MS", 1_000)
    monkeypatch.setattr(discovery, "_HUB_WAIT_MS", 3_000)


def _run(**kw):
    try:
        return discovery.discover(page_wait_seconds=0.0, headed=False, **kw)
    except Exception as exc:  # no browser installed on this machine
        if "Executable doesn't exist" in str(exc):
            pytest.skip("Chromium not installed")
        raise


def test_pages_until_cutoff_and_selects_big_events(fake_melee):
    since = datetime(2026, 9, 1, tzinfo=UTC)
    result = _run(since=since, min_players=100, stop_after_old=16)
    assert "passed the cutoff" in result.stop_reason
    # Events every 2 days from Oct 20; Sep 1 is index 24, so 25 qualify by date,
    # every 5th is big: indices 0,5,10,15,20 -> 5 events.
    assert [e.title for e in result.selected] == [f"Event {i}" for i in (0, 5, 10, 15, 20)]
    assert len(result.scanned) < TOTAL_PAGES * 8  # stopped early, didn't read everything


def test_stops_when_melee_runs_out(fake_melee):
    result = _run(since=datetime(2020, 1, 1, tzinfo=UTC), min_players=100)
    assert result.stop_reason == f"no more results after {TOTAL_PAGES} pages"
    assert len(result.scanned) == TOTAL_PAGES * 8


def test_accepts_cookie_consent_then_finds_the_hub(monkeypatch, short_waits):
    since = datetime(2026, 9, 1, tzinfo=UTC)
    _serve(monkeypatch, _page(FAKE_PAGE))
    plain = _run(since=since, min_players=100, stop_after_old=16)
    _serve(monkeypatch, _page(CONSENT_PAGE))
    walled = _run(since=since, min_players=100, stop_after_old=16)
    assert walled.selected == plain.selected
    assert walled.scanned == plain.scanned
    assert walled.stop_reason == plain.stop_reason


def test_no_hub_fails_loudly_and_keeps_the_page(monkeypatch, short_waits, tmp_path, caplog):
    monkeypatch.setenv("DATA_ROOT", str(tmp_path))
    _serve(monkeypatch, DEAD_PAGE)
    with caplog.at_level("WARNING"), \
            pytest.raises(ContractError, match="never set up its SignalR searchHub"):
        _run(since=datetime(2026, 9, 1, tzinfo=UTC))
    saved = list((tmp_path / "discovery").glob("search-page-*.html"))
    assert len(saved) == 1
    assert "Something else entirely" in saved[0].read_text(encoding="utf-8")
    # the log says what the page's JS world looked like, so a run's log is enough to diagnose
    line = next(r.message for r in caplog.records if "search page state at failure" in r.message)
    state = json.loads(line.split("failure: ", 1)[1])
    assert state["searchHub"] is False and state["signalr_core"] is False
    assert {"scripts_external", "scripts_gated", "cookies", "dialogs"} <= set(state)


def test_rejected_search_call_is_a_contract_error_with_the_pages_own_call_logged(
        monkeypatch, short_waits, tmp_path, caplog):
    """A hub that rejects our ``search`` (the 12-22 failure, #80) must end in a
    ContractError after the retries — never a raw Playwright error — with the
    page's own call and what it received in the log, and the page kept."""
    monkeypatch.setenv("DATA_ROOT", str(tmp_path))
    monkeypatch.setattr(discovery, "_RETRY_WAIT_MS", 100)
    _serve(monkeypatch, REJECTING_PAGE)
    with caplog.at_level("INFO"), \
            pytest.raises(ContractError, match="search hub gave no results") as info:
        _run(since=datetime(2026, 9, 1, tzinfo=UTC))
    detail = str(info.value)
    assert "Failed to invoke 'Search'" in detail and "'stage': 'invoke'" in detail
    assert "'token': True" in detail and "tok" not in detail.split("tokenLen")[-1][:20]
    retries = [r for r in caplog.records if "attempt" in r.message and "retrying" in r.message]
    assert len(retries) == 3
    saved = list((tmp_path / "discovery").glob("search-page-*.html"))
    assert len(saved) == 1
    line = next(r.message for r in caplog.records
                if "core SignalR capture at failure" in r.message)
    hub = json.loads(line.split("failure: ", 1)[1])
    own = [c for c in hub["calls"] if c["name"] == "search"]
    assert own and json.loads(own[0]["args"]) == [{"token": "tok", "requestId": "r1",
                                                   "page": 1, "filters": ["Modern", "Past"]}]
    assert own[0].get("ok") is True
    assert hub["received"] and hub["received"][0]["name"] == "receiveResponse"


def test_capture_hook_records_core_signalr_calls():
    """The init script hooks window.signalR as the page assigns it and records the
    connections built and the invoke/send calls made (name + arguments)."""
    from playwright.sync_api import sync_playwright

    fake = """
    <html><body><script>
      window.signalR = { HubConnectionBuilder: class {
        withUrl(u) { this.u = u; return this; }
        build() { return { baseUrl: this.u, state: 'Connected', _methods: {receiveresponse: []},
                           invoke(name, ...args) { return Promise.resolve(args.length); },
                           send(name, ...args) { return Promise.resolve(); } }; }
      } };
      const c = new signalR.HubConnectionBuilder().withUrl('/hubs/search').build();
      c.invoke('Search', 'tok', 1, {page: 2}).then(n => { window.__n = n; });
      c.send('Ping');
    </script></body></html>"""
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as exc:  # no browser installed on this machine (CI)
            if "Executable doesn't exist" in str(exc):
                pytest.skip("Chromium not installed")
            raise
        ctx = browser.new_context()
        ctx.add_init_script(discovery._CAPTURE_HUB_SCRIPT)
        page = ctx.new_page()
        page.set_content(fake)
        page.wait_for_function("() => window.__n !== undefined")
        state = page.evaluate(discovery._HUB_CAPTURE_STATE_JS)
        browser.close()
    assert state["hooked"] is True
    assert state["connections"] == [{"url": "/hubs/search", "state": "Connected",
                                     "handlers": ["receiveresponse"]}]
    assert [c["name"] for c in state["calls"]] == ["Search", "Ping"]
    assert json.loads(state["calls"][0]["args"]) == ["tok", 1, {"page": 2}]
