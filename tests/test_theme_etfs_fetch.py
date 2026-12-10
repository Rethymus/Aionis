"""Hermetic tests for the theme_etfs Global X dated-URL descent.

The 2026-10-14 Global X WordPress→Next.js/Vercel migration removed the
fund-page HTML href that ``_resolve_file`` used to scrape (diagnosis:
``reports/audits/2026-12-10-theme-etfs-upstream-drift.md``); the fix probes
the still-live dated asset URLs newest-first and reuses the winning probe's
response. These tests pin the three required behaviors on a fake transport
(monkeypatched ``requests.get`` — zero network, the ``test_ff5_ingest.py``
precedent) plus faked DNS and spacing-clock seams:

* first-candidate hit — ET-today's dated URL answers → exactly one GET, and
  the returned response IS the probe response (never re-fetched);
* 404 day-by-day descent — a missing newest file steps back one day at a
  time and stops at the first published day;
* honest exhaustion — every candidate 404 → RuntimeError listing the tried
  dates; a non-404 HTTP status fails WITHOUT descending;
* iShares direct-URL specs are pinned unchanged (one GET, no descent).

Labeled unit-test fixtures only: the canned CSV strings never enter any
research pipeline.
"""

from __future__ import annotations

import socket
from datetime import date
from itertools import count

import pytest
import requests

from aionis.ingest import _url_guard, theme_etfs
from aionis.ingest.http_policy import (
    HostSpacingPolicy,
    HttpRequestPolicy,
    HTTPStatusError,
)

_DATES = ["20261210", "20261209", "20261208", "20261207", "20261206", "20261205"]
_GX_URL = "https://assets.globalxetfs.com/funds/holdings/{slug}_full-holdings_{d}.csv"


class _FakeResponse:
    """The minimal requests.Response surface _resolve_file touches."""

    def __init__(self, status_code: int, text: str = "") -> None:
        self.status_code = status_code
        self.text = text
        self.headers: dict[str, str] = {}


def _wire(
    monkeypatch: pytest.MonkeyPatch, responder, dates: list[str]
) -> list[str]:
    """Fake the transport + DNS + spacing-clock seams; return requested URLs."""
    urls: list[str] = []

    def fake_get(url: str, **kwargs: object) -> _FakeResponse:
        urls.append(url)
        return responder(url)

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(
        _url_guard,
        "_getaddrinfo",
        lambda *a, **k: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))
        ],
    )
    tick = count()  # strictly increasing fake monotonic clock → zero wall time
    monkeypatch.setattr(
        theme_etfs,
        "_POLICY",
        HttpRequestPolicy(
            spacing=HostSpacingPolicy(
                clock=lambda: next(tick), sleeper=lambda _s: None
            ),
            retry_exceptions=(requests.RequestException,),
        ),
    )
    monkeypatch.setattr(theme_etfs, "_gx_candidate_dates", lambda today=None: dates)
    return urls


# --- candidate-date generation -------------------------------------------------


def test_gx_candidate_dates_newest_first_exactly_six() -> None:
    got = theme_etfs._gx_candidate_dates(today=date(2026, 12, 10))
    assert got == _DATES


# --- the three pinned descent behaviors ----------------------------------------


def test_gx_first_candidate_hit_costs_one_get(monkeypatch) -> None:
    """Fresh publish day: the first probed URL answers → one GET, and the
    returned response is the probe response itself (probe = the fetch)."""
    hit = _FakeResponse(200, "csv-body")
    urls = _wire(monkeypatch, lambda _url: hit, _DATES)

    url, resp = theme_etfs._resolve_file("AIQ", theme_etfs.FUND_DEFS["AIQ"])

    assert urls == [_GX_URL.format(slug="aiq", d="20261210")]
    assert url == urls[0]
    assert resp is hit  # never re-fetched


def test_gx_404_descends_day_by_day_then_stops(monkeypatch) -> None:
    """Two newest days unpublished (404) → the third answers; the descent
    stops at the first published day instead of probing further back."""
    published = _FakeResponse(200, "csv-body")

    def responder(url: str) -> _FakeResponse:
        return published if url.endswith("_20261208.csv") else _FakeResponse(404)

    urls = _wire(monkeypatch, responder, _DATES)

    url, resp = theme_etfs._resolve_file("LIT", theme_etfs.FUND_DEFS["LIT"])

    assert urls == [
        _GX_URL.format(slug="lit", d="20261210"),
        _GX_URL.format(slug="lit", d="20261209"),
        _GX_URL.format(slug="lit", d="20261208"),
    ]
    assert url == urls[-1]
    assert resp is published


def test_gx_all_candidates_404_fail_honestly(monkeypatch) -> None:
    """Exhausted descent: honest RuntimeError listing the tried dates —
    never a fabricated URL, never a silent gap."""
    urls = _wire(monkeypatch, lambda _url: _FakeResponse(404), _DATES)

    with pytest.raises(RuntimeError, match="no dated Global X holdings CSV for BOTZ"):
        theme_etfs._resolve_file("BOTZ", theme_etfs.FUND_DEFS["BOTZ"])

    assert urls == [
        _GX_URL.format(slug="botz", d=d) for d in _DATES
    ]  # all six probed, newest first, then honest failure


def test_gx_non_404_status_fails_without_descending(monkeypatch) -> None:
    """Only 404 means 'no file that day'; a 403 (or any other HTTP status)
    fails immediately — no descent storm against a refusing host."""
    urls = _wire(monkeypatch, lambda _url: _FakeResponse(403), _DATES)

    with pytest.raises(HTTPStatusError, match="403"):
        theme_etfs._resolve_file("BUG", theme_etfs.FUND_DEFS["BUG"])

    assert len(urls) == 1


# --- iShares path pinned unchanged ----------------------------------------------


def test_ishares_direct_url_unchanged_one_get(monkeypatch) -> None:
    """The four iShares specs keep their pinned direct URL: one GET, no
    descent, whatever the Global X lane does."""
    direct = _FakeResponse(200, "csv-body")
    urls = _wire(monkeypatch, lambda _url: direct, _DATES)

    url, resp = theme_etfs._resolve_file("SOXX", theme_etfs.FUND_DEFS["SOXX"])

    assert urls == [theme_etfs.FUND_DEFS["SOXX"]["url"]]
    assert url == urls[0]
    assert resp is direct
