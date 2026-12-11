"""13D efts self-filing filter — hermetic (no network).

Pins :mod:`aionis.ingest.stakes_13d_efts`: the filer CIK is resolved from the
efts ``ciks[]`` array independent of array ORDER (the live probe showed the
issuer sits at index 0 for some issuers, index 1 for others); self-filings
(``filer_cik == issuer_cik``) are dropped; the verified query carries a 10-digit
zero-padded CIK + the root form ``SC 13D``; cache hits make no call; and
``from=`` paginates issuers with >100 hits. This file also hosts the B'-2
SINGLE-SOURCE shared-policy retry wiring proof for all three EDGAR fetchers
(stakes_13d / stakes_13d_efts / form_ipo): linear backoff args + permanent-4xx
exit conversion per fetcher — the shared retry machine itself is direct-tested
in ``test_http_policy.py`` (:93/:132/:151). Mirrors the offline pattern of
``test_stakes_13d``.
"""
from __future__ import annotations

import json

import pandas as pd
import pytest
import requests

from aionis.ingest import form_ipo, stakes_13d, stakes_13d_efts, universe
from aionis.ingest.http_policy import HttpRequestPolicy

ISSUER = 320193  # AAPL
FILER = 1234567
START, END = "2018-01-01", "2018-12-31"


class _Resp:
    def __init__(self, payload, status_code=200):
        self._p = payload
        self.status_code = status_code
        self.headers = {}

    def json(self): return self._p


def _hit(ciks, adsh, date, form="SC 13D"):
    """One efts hit shaped like the verified live response."""
    return {"_index": "edgar", "_id": adsh, "_score": 1.0, "_source": {
        "ciks": ciks, "adsh": adsh, "file_date": date, "form": form,
        "display_names": [f"name-{c}" for c in ciks], "root_forms": ["SC 13D"],
    }}


def _efts(hits, total=None):
    n = total if total is not None else len(hits)
    return {"took": 1, "timed_out": False, "_shards": {}, "hits": {
        "total": {"value": n, "relation": "eq"}, "hits": hits,
    }}


def _install_policy(monkeypatch, sleeps=None):
    now = [0.0]

    def sleep(seconds):
        if sleeps is not None:
            sleeps.append(seconds)
        now[0] += seconds

    monkeypatch.setattr(
        universe,
        "_HTTP_POLICY",
        HttpRequestPolicy(
            clock=lambda: now[0],
            sleeper=sleep,
            retry_exceptions=(requests.RequestException,),
        ),
    )


def _no_network(monkeypatch, url_map, sleeps=None):
    """Serve a URL map through the shared policy with fake time."""
    calls: list[str] = []

    def fake(url, headers=None, timeout=None):
        calls.append(url)
        if url in url_map:
            return _Resp(url_map[url])
        raise AssertionError(f"unexpected URL: {url}")

    monkeypatch.setattr(requests, "get", fake)
    _install_policy(monkeypatch, sleeps)
    return calls


def _fetch(cache_dir):
    """Standard fetch (ISSUER over [START, END]) — DRY over the repeated call
    sites; the full arg list lives in one place."""
    return stakes_13d_efts.fetch_13d_filings_with_filer(
        ISSUER, start=START, end=END, cache_dir=cache_dir,
    )


# --- filer extraction (order-independent) ----------------------------------


def test_fetch_resolves_filer_independent_of_ciks_order(monkeypatch, tmp_path):
    """The issuer may sit at index 0 OR index 1 of ``ciks[]`` (live probe: CACC
    idx 0, BAC idx 1). The filer is the named CIK that is NOT the issuer — so
    both orderings must yield the same filer_cik."""
    url = stakes_13d_efts._efts_url(ISSUER, START, END, 0)
    hits = [
        _hit([f"{FILER:010d}", f"{ISSUER:010d}"], "A-filer-first", "2018-03-01"),
        _hit([f"{ISSUER:010d}", f"{FILER:010d}"], "B-issuer-first", "2018-04-01"),
    ]
    _no_network(monkeypatch, {url: _efts(hits)})

    df = _fetch(tmp_path)

    assert list(df["filer_cik"]) == [FILER, FILER]
    assert list(df["issuer_cik"]) == [ISSUER, ISSUER]
    assert df["filing_date"].is_monotonic_increasing


# --- self-filing drop -------------------------------------------------------


def test_filter_external_drops_self_filings(monkeypatch, tmp_path):
    """A filing whose only named CIK is the issuer is a self-filing (banks file
    SC 13D on their own stock); filter_external_13d must drop it and keep the
    external filer."""
    url = stakes_13d_efts._efts_url(ISSUER, START, END, 0)
    hits = [
        _hit([f"{FILER:010d}", f"{ISSUER:010d}"], "EXT", "2018-03-01"),   # external
        _hit([f"{ISSUER:010d}"], "SELF", "2018-05-01"),                   # self-filing
    ]
    _no_network(monkeypatch, {url: _efts(hits)})
    df = _fetch(tmp_path)

    ext = stakes_13d_efts.filter_external_13d(df)

    assert list(ext["accession"]) == ["EXT"]            # self-filing dropped
    assert list(df["accession"]) == ["EXT", "SELF"]     # input unchanged


def test_filter_external_does_not_mutate_input(monkeypatch, tmp_path):
    url = stakes_13d_efts._efts_url(ISSUER, START, END, 0)
    hits = [_hit([f"{ISSUER:010d}"], "SELF", "2018-05-01")]
    _no_network(monkeypatch, {url: _efts(hits)})
    df = _fetch(tmp_path)
    before = df.copy()

    stakes_13d_efts.filter_external_13d(df)

    pd.testing.assert_frame_equal(df, before)   # input not mutated


def test_external_13d_events_drops_self_in_one_call(monkeypatch, tmp_path):
    url = stakes_13d_efts._efts_url(ISSUER, START, END, 0)
    hits = [
        _hit([f"{FILER:010d}", f"{ISSUER:010d}"], "EXT", "2018-03-01"),
        _hit([f"{ISSUER:010d}"], "SELF", "2018-05-01"),
    ]
    _no_network(monkeypatch, {url: _efts(hits)})

    df = stakes_13d_efts.external_13d_events(ISSUER, start=START, end=END, cache_dir=tmp_path)

    assert list(df["accession"]) == ["EXT"]
    assert (df["filer_cik"] != df["issuer_cik"]).all()


# --- verified query shape ---------------------------------------------------


def test_url_carries_zero_padded_cik_and_root_form():
    """Pin the verified efts query: 10-digit zero-padded CIK, root form
    ``SC 13D`` (NOT the comma list that drops originals), custom date range."""
    url = stakes_13d_efts._efts_url(ISSUER, START, END, 0)
    assert "ciks=0000320193" in url          # 10-digit zero-padded (plain -> 0 hits)
    assert "forms=SC%2013D" in url            # root form; expands to SC 13D/A
    assert "dateRange=custom" in url
    assert f"startdt={START}" in url and f"enddt={END}" in url
    assert "from=0" in url


# --- date range (defense-in-depth; efts bounds server-side) -----------------


def test_date_range_filters_out_of_window_hit(monkeypatch, tmp_path):
    url = stakes_13d_efts._efts_url(ISSUER, START, END, 0)
    hits = [
        _hit([f"{FILER:010d}", f"{ISSUER:010d}"], "PRE", "2015-01-01"),  # before start
        _hit([f"{FILER:010d}", f"{ISSUER:010d}"], "IN", "2018-06-01"),   # in window
        _hit([f"{FILER:010d}", f"{ISSUER:010d}"], "POST", "2027-01-01"),  # after end
    ]
    calls = _no_network(monkeypatch, {url: _efts(hits)})

    df = _fetch(tmp_path)

    assert list(df["accession"]) == ["IN"]
    assert any(f"startdt={START}" in c and f"enddt={END}" in c for c in calls)  # bounded request


# --- pagination across from= pages ------------------------------------------


def test_paginates_across_from_pages(monkeypatch, tmp_path):
    """Issuers with >100 hits are paginated via ``from=`` (verified: BAC 2016–2024
    = 287, recovered across from=0/100/200). Here _PAGE_SIZE is shrunk to 2 so a
    3-hit response exercises the from=0 -> from=2 walk hermetically."""
    monkeypatch.setattr(stakes_13d_efts, "_PAGE_SIZE", 2)
    hits = [
        _hit([f"{FILER:010d}", f"{ISSUER:010d}"], "A", "2018-01-10"),
        _hit([f"{FILER:010d}", f"{ISSUER:010d}"], "B", "2018-02-10"),
        _hit([f"{FILER:010d}", f"{ISSUER:010d}"], "C", "2018-03-10"),
    ]
    url_map = {
        stakes_13d_efts._efts_url(ISSUER, START, END, 0): _efts(hits[0:2], total=3),
        stakes_13d_efts._efts_url(ISSUER, START, END, 2): _efts(hits[2:3], total=3),
    }
    calls = _no_network(monkeypatch, url_map)

    df = _fetch(tmp_path)

    assert set(df["accession"]) == {"A", "B", "C"}
    assert len(df) == 3
    # both pages fetched, in order
    assert stakes_13d_efts._efts_url(ISSUER, START, END, 0) in calls
    assert stakes_13d_efts._efts_url(ISSUER, START, END, 2) in calls


# --- cache + shared-policy retry wiring (B'-2 single source) -----------------
#
# All three EDGAR fetchers (stakes_13d / stakes_13d_efts / form_ipo — the last
# via ``form4_efts._get_json``) reach the network only through
# ``universe._policy_get`` -> ``HttpRequestPolicy``. The shared retry machine
# is pinned directly in ``test_http_policy.py`` (:93 retryable-status backoff,
# :132 permanent-4xx zero-sleep, :151 retry-count upper bound), so the
# per-file backoff / 5xx / 4xx triplicates are folded into ONE parameterized
# wiring proof. Each case keeps its fetcher's own judgment surface:
# (1) the fetcher's own ``retries=4 / backoff=4 / linear`` args reach the
# policy — two transient failures then success cost exactly sleeps
# [4.0, 8.0] and the payload is recovered; (2) the fetcher-side permanent-4xx
# EXIT conversion stays intact — RuntimeError naming the status, one call,
# zero sleep.


def test_cache_hit_makes_no_call(monkeypatch, tmp_path):
    # pre-seed the assembled-hit-list cache (the format _fetch_efts_hits writes)
    fp = tmp_path / f"efts_13d_{ISSUER:010d}_{START}_{END}.json"
    sources = [_hit([f"{FILER:010d}", f"{ISSUER:010d}"], "CACHED", "2018-04-01")["_source"]]
    fp.write_text(json.dumps(sources))
    _no_network(monkeypatch, {})  # empty map -> any call raises

    df = _fetch(tmp_path)

    assert list(df["accession"]) == ["CACHED"]


_IPO_HIT = {
    "ciks": ["0001786471"],
    "display_names": ["Aptera Motors Corp  (SEV)  (CIK 0001786471)"],
    "display_symbols": None,  # null on every live-probed hit
    "file_date": "2026-08-20",
    "form": "S-1",
    "adsh": "0001493152-26-000001",
    "root_forms": ["S-1"],
}


@pytest.mark.parametrize("fetcher", ["stakes_13d", "stakes_13d_efts", "form_ipo"])
def test_fetcher_retry_wiring_via_shared_policy(monkeypatch, tmp_path, fetcher):
    """Per-fetcher ``_policy_get`` wiring proof (see the section comment)."""
    if fetcher == "stakes_13d":
        payload = {"cik": "0000001098"}  # fetch_submissions returns the JSON verbatim
        expected_calls = 3  # one logical request: 2 failures + 1 success
        expected_sleeps = [4.0, 8.0]

        def entry(cache_dir):
            return stakes_13d.fetch_submissions(1098, cache_dir=cache_dir)

        def serve(url: str) -> _Resp:
            return _Resp(payload)

        def check(result) -> None:
            assert result == payload
    elif fetcher == "stakes_13d_efts":
        hits = [_hit([f"{FILER:010d}", f"{ISSUER:010d}"], "X", "2018-01-01")]
        expected_calls = 3  # one logical request: 2 failures + 1 success
        expected_sleeps = [4.0, 8.0]

        def entry(cache_dir):
            return stakes_13d_efts.fetch_13d_filings_with_filer(
                ISSUER, start=START, end=END, cache_dir=cache_dir,
            )

        def serve(url: str) -> _Resp:
            return _Resp(_efts(hits))

        def check(result) -> None:
            assert list(result["accession"]) == ["X"]
    else:  # form_ipo: one closed day -> one query per root form
        expected_calls = 4  # S-1 query: 2 failures + 1 success; then 424B4: 1
        # linear backoff for the two S-1 failures, then the policy's >=2s
        # host-spacing sleep before the second same-host query (424B4)
        expected_sleeps = [4.0, 8.0, 2.0]

        def entry(cache_dir):
            return form_ipo.fetch_ipo_filings(
                start="2026-08-20", end="2026-08-20", cache_dir=cache_dir,
            )

        def serve(url: str) -> _Resp:
            if "forms=S-1" in url:
                return _Resp(_efts([{"_source": _IPO_HIT}]))
            return _Resp(_efts([]))

        def check(result) -> None:
            assert list(result["accession"]) == ["0001493152-26-000001"]

    # Distinct cache dirs per scenario: a successful scenario-A fetch writes
    # real cache files, which would silently satisfy scenario B's entry (cache
    # hit -> no HTTP -> no raise) if they shared one directory.
    wiring_dir = tmp_path / "wiring"
    exit_dir = tmp_path / "exit"

    # (1) transient wiring: 2 ConnectionErrors then success == linear [4.0, 8.0]
    state = {"n": 0}
    sleeps: list[float] = []

    def flaky(url, headers=None, timeout=None):
        state["n"] += 1
        if state["n"] < 3:
            raise requests.ConnectionError("SSL: UNEXPECTED_EOF_WHILE_READING")
        return serve(url)

    monkeypatch.setattr(requests, "get", flaky)
    _install_policy(monkeypatch, sleeps)

    check(entry(wiring_dir))

    assert state["n"] == expected_calls
    assert sleeps == expected_sleeps

    # (2) permanent-4xx exit conversion: RuntimeError, one call, zero sleep
    calls = {"n": 0}
    sleeps_4xx: list[float] = []

    def permanent(url, headers=None, timeout=None):
        calls["n"] += 1
        return _Resp(None, status_code=404)

    monkeypatch.setattr(requests, "get", permanent)
    _install_policy(monkeypatch, sleeps_4xx)

    with pytest.raises(RuntimeError, match="404"):
        entry(exit_dir)
    assert calls["n"] == 1
    assert sleeps_4xx == []


# --- empty is safe ----------------------------------------------------------


def test_fetch_empty_is_safe(monkeypatch, tmp_path):
    url = stakes_13d_efts._efts_url(ISSUER, START, END, 0)
    _no_network(monkeypatch, {url: _efts([])})
    df = _fetch(tmp_path)
    assert df.empty
    assert list(df.columns) == ["issuer_cik", "filer_cik", "filing_date", "accession", "form"]
    # filter on an empty frame is a no-op (and does not mutate)
    assert stakes_13d_efts.filter_external_13d(df).empty
