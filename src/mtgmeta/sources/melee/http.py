"""A deliberately slow HTTP client for Melee's public pages.

Rules it enforces:

* one request at a time, at least ``interval`` seconds apart (2 s floor);
* exponential backoff on HTTP 429, and a hard stop after ``max_429`` in a row;
* a short retry on transient 5xx/network errors, and a long one (30 s, 60 s,
  120 s) on connect/read timeouts, which usually mean the site is struggling;
* a browser User-Agent (Melee's WAF answers 403 to anything else), with the
  contact address carried in a ``From`` header instead.
"""

from __future__ import annotations

import logging
import time
from urllib.parse import urlencode

import httpx

from mtgmeta import __version__
from mtgmeta.config import MIN_MELEE_INTERVAL

from . import BASE_URL

log = logging.getLogger(__name__)

# Melee's firewall rejects non-browser User-Agents outright, so requests present
# as the browser whose AJAX calls these endpoints exist for. Who is actually
# asking stays visible in the From header.
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
)


class RateLimitedError(RuntimeError):
    """Melee kept answering 429. The run stops rather than pushing harder."""


# Waits before the 1st, 2nd, 3rd... retry of a request that timed out. A timeout
# is the site (or the path to it) struggling, so the retries are spaced far
# enough apart to let it recover; the last value repeats if max_retries is larger.
TIMEOUT_BACKOFF = (30.0, 60.0, 120.0)


class PoliteClient:
    def __init__(
        self,
        contact_email: str,
        interval: float = 2.5,
        max_429: int = 3,
        max_retries: int = 3,
        timeout: float = 60.0,
        transport: httpx.BaseTransport | None = None,
        sleep=time.sleep,
        clock=time.monotonic,
        base_url: str = BASE_URL,
        timeout_backoff: tuple[float, ...] = TIMEOUT_BACKOFF,
    ) -> None:
        if not contact_email:
            raise ValueError("Set MELEE_CONTACT_EMAIL so requests identify who is making them.")
        self.interval = max(interval, MIN_MELEE_INTERVAL)
        self.max_429 = max_429
        self.max_retries = max_retries
        self.timeout_backoff = tuple(timeout_backoff) or TIMEOUT_BACKOFF
        self._sleep = sleep
        self._clock = clock
        self._last: float | None = None
        self.requests_made = 0
        self._client = httpx.Client(
            base_url=base_url,
            timeout=timeout,
            transport=transport,
            follow_redirects=False,
            headers={
                "User-Agent": BROWSER_UA,
                "From": contact_email,
                "X-Client": f"mtg-modern-meta-engine/{__version__}",
                "Accept-Language": "en-US,en;q=0.9",
            },
        )

    # -- pacing -------------------------------------------------------------
    def _wait_turn(self) -> None:
        if self._last is not None:
            remaining = self.interval - (self._clock() - self._last)
            if remaining > 0:
                self._sleep(remaining)
        self._last = self._clock()

    # -- core ---------------------------------------------------------------
    def _send(self, method: str, path: str, **kwargs) -> httpx.Response:
        consecutive_429 = 0
        failures = 0
        while True:
            self._wait_turn()
            try:
                response = self._client.request(method, path, **kwargs)
                self.requests_made += 1
            except httpx.TransportError as exc:
                failures += 1
                if failures > self.max_retries:
                    raise
                if isinstance(exc, httpx.TimeoutException):
                    wait = self.timeout_backoff[min(failures, len(self.timeout_backoff)) - 1]
                else:
                    wait = self.interval * 2**failures
                log.warning("network error on %s %s (%s); retry %d/%d in %.0fs",
                            method, path, exc, failures, self.max_retries, wait)
                self._sleep(wait)
                continue

            if response.status_code == 429:
                consecutive_429 += 1
                if consecutive_429 >= self.max_429:
                    raise RateLimitedError(
                        f"{consecutive_429} consecutive 429s on {path}; stopping the run"
                    )
                backoff = self.interval * 2 ** (consecutive_429 + 1)
                log.warning("429 on %s; backing off %.0fs", path, backoff)
                self._sleep(backoff)
                continue

            if response.status_code >= 500:
                failures += 1
                if failures > self.max_retries:
                    response.raise_for_status()
                self._sleep(self.interval * 2**failures)
                continue

            response.raise_for_status()
            return response

    def get_text(self, path: str, referer: str | None = None) -> str:
        headers = {"Referer": referer or f"{BASE_URL}/"}
        return self._send("GET", path, headers=headers).text

    def post_form_json(self, path: str, form: list[tuple[str, str]], referer: str) -> dict:
        headers = {
            "Referer": referer,
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "X-Requested-With": "XMLHttpRequest",
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        }
        body = urlencode(form).encode()
        return self._send("POST", path, content=body, headers=headers).json()

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> PoliteClient:
        return self

    def __exit__(self, *exc) -> None:
        self.close()
