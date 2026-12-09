"""Single-day shard cache keys (B2) — hermetic tests, zero network.

Pins :mod:`aionis.ingest.efts_day_cache` (the pure key helpers shared by the
whole-market EFTS lanes) plus the functional cache contract through one
consumer (:mod:`aionis.ingest.form_d`):

* ``day_shards``: inclusive ascending day lists, month/year boundaries,
  single day, reversed -> [].
* ``day_is_closed``: strictly-before-today — today keeps receiving filings
  and is NEVER cached.
* ``day_shard_path``: the ``{prefix}_{YYYY-MM-DD}.json`` single-date key,
  shape-incompatible with the retired ``{prefix}_{start}_{end}`` window keys
  (the B2 compatibility decision: old window files are DEPRECATED — never
  re-read, never migrated; gitignored regenerable display caches).
* Functional (form_d): closed days write shards and are permanent hits (a
  second run makes zero HTTP); the unclosed day (== today) is fetched live
  every run and writes NO shard.
"""
from __future__ import annotations

from pathlib import Path

import pytest
import requests

from aionis.ingest import form_d, universe
from aionis.ingest.efts_day_cache import (
    day_is_closed,
    day_shard_path,
    day_shards,
)
from aionis.ingest.http_policy import HttpRequestPolicy

# --- day_shards (pure) --------------------------------------------------------


def test_day_shards_inclusive_ascending() -> None:
    assert day_shards("2026-01-30", "2026-02-02") == [
        "2026-01-30", "2026-01-31", "2026-02-01", "2026-02-02",
    ]


def test_day_shards_crosses_year_boundary() -> None:
    assert day_shards("2025-12-30", "2026-01-02") == [
        "2025-12-30", "2025-12-31", "2026-01-01", "2026-01-02",
    ]


def test_day_shards_single_day() -> None:
    assert day_shards("2026-08-22", "2026-08-22") == ["2026-08-22"]


def test_day_shards_reversed_is_empty() -> None:
    assert day_shards("2026-08-22", "2026-08-01") == []


# --- day_is_closed (pure, today injectable) -----------------------------------


def test_day_is_closed_strictly_before_today() -> None:
    assert day_is_closed("2026-12-08", today="2026-12-09") is True
    assert day_is_closed("2026-12-09", today="2026-12-09") is False
    assert day_is_closed("2026-12-10", today="2026-12-09") is False


# --- day_shard_path (pure key shape) ------------------------------------------


def test_day_shard_path_is_single_date_key() -> None:
    p = day_shard_path("efts_form_d", "2026-08-22", Path("cache"))
    assert str(p).replace("\\", "/").endswith("cache/efts_form_d_2026-08-22.json")
    # Shape-incompatible with the retired window key: exactly ONE date.
    assert "_2026-08-22_" not in p.name


# --- functional contract through form_d (mocked HTTP, tmp cache) ---------------


class _Resp:
    def __init__(self, payload, status_code=200):
        self._p = payload
        self.status_code = status_code
        self.headers = {}

    def json(self):
        return self._p


def _src(cik: int, adsh: str, date: str) -> dict:
    return {
        "ciks": [f"{cik:010d}"],
        "display_names": [f"Co {cik}  (CIK {cik:010d})"],
        "display_symbols": None,
        "file_date": date,
        "form": "D",
        "adsh": adsh,
        "root_forms": ["D"],
    }


def _efts(sources) -> dict:
    hits = [{"_id": s.get("adsh", ""), "_source": s} for s in sources]
    return {"hits": {"total": {"value": len(sources), "relation": "eq"}, "hits": hits}}


def _install_policy(monkeypatch) -> None:
    # Clock must ADVANCE inside the fake sleeper: HostSpacingPolicy.wait
    # loops while now < target (next slot) — a constant clock spins forever.
    now = [0.0]

    def sleeper(seconds: float) -> None:
        now[0] += seconds

    monkeypatch.setattr(
        universe,
        "_HTTP_POLICY",
        HttpRequestPolicy(
            clock=lambda: now[0],
            sleeper=sleeper,
            retry_exceptions=(requests.RequestException,),
        ),
    )


def _serve_days(monkeypatch, day_payload: dict[str, dict]):
    """Serve per-DAY payloads (startdt==enddt==day); unexpected URLs fail."""
    calls: list[str] = []

    def fake(url, headers=None, timeout=None):
        calls.append(url)
        day = url.split("startdt=")[1].split("&")[0]
        if day in day_payload:
            return _Resp(day_payload[day])
        raise AssertionError(f"unexpected URL: {url}")

    monkeypatch.setattr(requests, "get", fake)
    _install_policy(monkeypatch)
    return calls


def test_closed_days_cached_and_permanent_hits(monkeypatch, tmp_path) -> None:
    # Two historic (closed) days, one filing each.
    calls = _serve_days(monkeypatch, {
        "2026-08-20": _efts([_src(1, "0000001-26-000001", "2026-08-20")]),
        "2026-08-21": _efts([_src(2, "0000001-26-000002", "2026-08-21")]),
    })

    df = form_d.fetch_form_d_filings(start="2026-08-20", end="2026-08-21",
                                     cache_dir=tmp_path)
    assert len(df) == 2
    assert len(calls) == 2  # one single-day query per shard
    # Both shards written for closed days.
    assert day_shard_path("efts_form_d", "2026-08-20", tmp_path).exists()
    assert day_shard_path("efts_form_d", "2026-08-21", tmp_path).exists()

    # Second run: permanent hits, ZERO HTTP (same empty server map would raise).
    _serve_days(monkeypatch, {})  # any call raises AssertionError
    df2 = form_d.fetch_form_d_filings(start="2026-08-20", end="2026-08-21",
                                      cache_dir=tmp_path)
    assert list(df2["accession"]) == list(df["accession"])


def test_unclosed_day_is_fetched_live_and_never_cached(monkeypatch, tmp_path) -> None:
    from datetime import date as date_t
    from datetime import timedelta

    today = date_t.today().isoformat()
    yesterday = (date_t.today() - timedelta(days=1)).isoformat()
    _serve_days(monkeypatch, {
        yesterday: _efts([_src(3, "0000001-26-000003", yesterday)]),
        today: _efts([_src(4, "0000001-26-000004", today)]),
    })

    df = form_d.fetch_form_d_filings(start=yesterday, end=today, cache_dir=tmp_path)
    assert len(df) == 2
    # The closed day persisted; the unclosed day wrote NOTHING.
    assert day_shard_path("efts_form_d", yesterday, tmp_path).exists()
    assert not day_shard_path("efts_form_d", today, tmp_path).exists()

    # Rerun: yesterday comes from its shard (no call), today is re-fetched
    # live (its rows may still be arriving) — exactly ONE new HTTP call.
    calls2 = _serve_days(monkeypatch, {
        today: _efts([_src(4, "0000001-26-000004", today)]),
    })
    df2 = form_d.fetch_form_d_filings(start=yesterday, end=today, cache_dir=tmp_path)
    assert len(df2) == 2
    assert len(calls2) == 1
    assert calls2[0].split("startdt=")[1].split("&")[0] == today


@pytest.mark.parametrize("prefix,day", [
    ("efts_fstream_8K", "2026-08-22"),
    ("efts_def14a", "2026-08-22"),
    ("efts_ipo_424B4", "2026-08-22"),
])
def test_lane_prefix_naming(tmp_path, prefix, day) -> None:
    """Every lane's shard key embeds its own prefix + exactly one date."""
    p = day_shard_path(prefix, day, tmp_path)
    assert p.name == f"{prefix}_{day}.json"
