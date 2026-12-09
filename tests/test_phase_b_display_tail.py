"""Hermetic tests for the display-tail incremental fetch (B1, zero network).

Pins the three load-bearing pieces of ``scripts/phase_b_fetch.py --display``:

1. Window boundary: a stale per-ticker cache fetches only the last
   ``_DISPLAY_TAIL_DAYS`` days (``_display_tail_start``), clamped at START.
2. Tail merge: the fetched tail appends onto the retained stale cache with
   keep-LAST dedupe (``_merge_tail``) so history survives the wide rebuild.
3. Batch parsing kernel (``market._from_alpaca_batch``) against a mocked
   ``_policy_get``: multi-symbol request, ``next_page_token`` pagination,
   hyphen->dot share-class wire mapping, dedupe on duplicated session bars.
4. The main() display flow end-to-end on a tmp cache: batch-first provider
   chain, Tiingo fallback for symbols the kernel cannot supply, per-ticker
   parquet schema (date + adjClose) — and the FROZEN path never enters the
   batch chain (byte-identical provider order: Tiingo serial first).

No test in this file performs I/O outside ``tmp_path`` or calls the network:
every provider function is stubbed in the ``phase_b_fetch`` namespace.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

_SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import phase_b_fetch as pbf  # noqa: E402

from aionis.ingest import market as mkt  # noqa: E402

# --- 1. Window boundary -------------------------------------------------------


def test_tail_start_is_last_bar_minus_ten_days() -> None:
    # Cache tail 2026-12-01 -> window opens 10 days back.
    assert pbf._display_tail_start(
        pd.Timestamp("2026-12-01"), pd.Timestamp("2026-12-09")
    ) == "2026-11-21"


def test_tail_start_normalizes_intraday_timestamp() -> None:
    # A cache row with a time-of-day component must not shift the window.
    assert pbf._display_tail_start(
        pd.Timestamp("2026-12-01 17:00:00"), pd.Timestamp("2026-12-09")
    ) == "2026-11-21"


def test_tail_start_clamps_at_frozen_start() -> None:
    # A cache last written within 10 days of START cannot ask for pre-2011 data.
    assert pbf._display_tail_start(
        pd.Timestamp("2011-01-03"), pd.Timestamp("2026-12-09")
    ) == "2011-01-01"


def test_tail_start_never_exceeds_target_end() -> None:
    # Clock skew: a cache AHEAD of the target end must not fetch the future.
    assert pbf._display_tail_start(
        pd.Timestamp("2027-01-05"), pd.Timestamp("2026-12-09")
    ) == "2026-12-09"


def test_display_tail_days_constant_is_pinned() -> None:
    # The window is a performance contract: guard against silent widening.
    assert pbf._DISPLAY_TAIL_DAYS == 10


# --- 2. Tail merge ------------------------------------------------------------


def test_merge_tail_keeps_last_and_sorts() -> None:
    cached = pd.Series(
        [1.0, 2.0], index=pd.DatetimeIndex(["2026-12-01", "2026-12-02"]), name="X"
    )
    tail = pd.Series(
        [2.5, 3.0], index=pd.DatetimeIndex(["2026-12-02", "2026-12-03"]), name="X"
    )
    merged = pbf._merge_tail(cached, tail)
    assert list(merged.index) == list(pd.DatetimeIndex(["2026-12-01", "2026-12-02", "2026-12-03"]))
    # keep='last': the fresh tail value wins on the shared session.
    assert merged.to_numpy().tolist() == [1.0, 2.5, 3.0]
    assert merged.name == "X"


def test_merge_tail_preserves_cached_history() -> None:
    cached = pd.Series(
        [10.0, 11.0, 12.0],
        index=pd.DatetimeIndex(["2020-01-01", "2020-01-02", "2020-01-03"]),
        name="Y",
    )
    tail = pd.Series([13.0], index=pd.DatetimeIndex(["2026-12-08"]), name="Y")
    merged = pbf._merge_tail(cached, tail)
    assert len(merged) == 4
    assert merged.iloc[0] == 10.0  # 2020 history intact
    assert merged.index.max() == pd.Timestamp("2026-12-08")


# --- 3. Batch parsing kernel (mocked policy, zero network) ---------------------


class _FakeResponse:
    def __init__(self, payload: dict, status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code
        self.text = json.dumps(payload)

    def json(self) -> dict:
        return self._payload


def _bar(sym_date: str, close: float) -> dict:
    return {"t": f"{sym_date}T04:00:00Z", "o": close, "h": close, "l": close, "c": close,
            "v": 1000, "n": 1, "vw": close}


def test_alpaca_batch_parses_pages_and_maps_hyphen_symbols(monkeypatch) -> None:
    pages = [
        _FakeResponse({
            "bars": {
                "AAPL": [_bar("2026-12-01", 100.0)],
                "BRK.B": [_bar("2026-12-01", 570.0), _bar("2026-12-02", 577.0)],
            },
            "next_page_token": "tok1",
        }),
        _FakeResponse({
            "bars": {
                "AAPL": [_bar("2026-12-02", 101.0)],
            },
        }),
    ]
    calls: list[dict] = []

    def fake_policy_get(url, **kwargs):
        calls.append(kwargs.get("params", {}))
        assert url == "https://data.alpaca.markets/v2/stocks/bars"
        return pages[len(calls) - 1]

    monkeypatch.setattr(mkt, "_policy_get", fake_policy_get)
    out = mkt._from_alpaca_batch(
        ["AAPL", "BRK-B"], "2026-12-01", "2026-12-02", "kid", "sk"
    )

    # Two page GETs, sequential, no extra spacing added by the kernel.
    assert len(calls) == 2
    assert calls[0]["symbols"] == "AAPL,BRK.B"  # hyphen -> dot on the wire
    assert calls[0]["timeframe"] == "1Day"
    assert calls[0]["adjustment"] == "all"
    assert calls[0]["feed"] == "iex"
    assert calls[1]["page_token"] == "tok1"  # pagination followed

    assert set(out) == {"AAPL", "BRK-B"}  # canonical hyphen form returned
    aapl = out["AAPL"]
    assert aapl.name == "AAPL"
    assert aapl.index.max() == pd.Timestamp("2026-12-02")
    assert aapl.to_numpy().tolist() == [100.0, 101.0]
    assert out["BRK-B"].to_numpy().tolist() == [570.0, 577.0]


def test_alpaca_batch_dedupes_across_pages_keep_last(monkeypatch) -> None:
    pages = [
        _FakeResponse({"bars": {"AAPL": [_bar("2026-12-01", 99.0)]},
                       "next_page_token": "t"}),
        _FakeResponse({"bars": {"AAPL": [_bar("2026-12-01", 100.0)]}}),
    ]
    it = iter(pages)

    monkeypatch.setattr(mkt, "_policy_get", lambda url, **kw: next(it))
    out = mkt._from_alpaca_batch(["AAPL"], "2026-12-01", "2026-12-01", "kid", "sk")
    # The later page's bar wins (same revision discipline as the tail merge).
    assert out["AAPL"].to_numpy().tolist() == [100.0]


def test_alpaca_batch_non_200_returns_empty_not_raise(monkeypatch) -> None:
    monkeypatch.setattr(
        mkt, "_policy_get", lambda url, **kw: _FakeResponse({"error": "x"}, status_code=403)
    )
    out = mkt._from_alpaca_batch(["AAPL"], "2026-12-01", "2026-12-02", "kid", "sk")
    assert out == {}  # the caller's fallback chain takes over


def test_alpaca_batch_rejects_oversized_batch_size(monkeypatch) -> None:
    monkeypatch.setattr(
        mkt, "_policy_get", lambda url, **kw: (_ for _ in ()).throw(AssertionError("no http"))
    )
    with pytest.raises(ValueError):
        mkt._from_alpaca_batch(["AAPL"], "2026-12-01", "2026-12-02", "kid", "sk",
                               batch_size=51)
    assert mkt._from_alpaca_batch([], "2026-12-01", "2026-12-02", "kid", "sk") == {}


# --- 4. main() display flow on a tmp cache -------------------------------------


def _seed_cache(pdir: Path, ticker: str, dates: list[str], closes: list[float]) -> None:
    pdir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"date": pd.DatetimeIndex(dates), "adjClose": closes}).to_parquet(
        pdir / f"{ticker}.parquet"
    )


def _run_main(monkeypatch, tmp_path: Path, display: bool,
              batch_fn, tiingo_fn, alpaca_fn) -> None:
    cache = tmp_path / "cache"
    cache.mkdir(exist_ok=True)
    # Pre-seed the fundamentals parquet so main() skips the SEC fetch.
    pd.DataFrame({"ticker": ["AAPL"]}).to_parquet(cache / "phase_b_fundamentals.parquet")
    monkeypatch.setattr(pbf, "CACHE", cache)
    monkeypatch.setattr(
        pbf, "build_oos_resolvable_universe",
        lambda: {"tickers": ["AAPL", "MSFT"], "ciks": {}},
    )
    monkeypatch.setattr(pbf, "_from_alpaca_batch", batch_fn)
    monkeypatch.setattr(pbf, "_from_tiingo", tiingo_fn)
    monkeypatch.setattr(pbf, "_from_alpaca", alpaca_fn)
    monkeypatch.setattr(sys, "argv", ["phase_b_fetch.py"] + (["--display"] if display else []))
    pbf.main()


def test_display_main_fetches_tail_window_and_merges(monkeypatch, tmp_path) -> None:
    pdir = tmp_path / "cache" / "prices"
    # AAPL: stale cache (last bar 15 days before the runtime "today") -> tail.
    # MSFT: no cache -> cold, full START..end window.
    _seed_cache(pdir, "AAPL", ["2026-11-01", "2026-11-20"], [230.0, 231.0])

    batch_calls: list[tuple[list[str], str, str]] = []

    def fake_batch(syms, start, end, kid, sk):
        batch_calls.append((list(syms), start, end))
        tail = pd.Series([240.0], index=pd.DatetimeIndex(["2026-12-08"]), name="AAPL")
        return {"AAPL": tail}

    def fake_tiingo(syms, start, end, key):
        # Only the cold ticker may fall through to Tiingo, full range.
        assert syms == ["MSFT"]
        assert start == pbf.START
        s = pd.Series([470.0, 471.0],
                      index=pd.DatetimeIndex(["2026-12-05", "2026-12-08"]), name="MSFT")
        return {"MSFT": s}

    def fail_alpaca(*_a, **_k):
        raise AssertionError("serial Alpaca must not run when the batch supplied every symbol")

    monkeypatch.setattr(pbf.settings, "tiingo_api_key", "k")
    monkeypatch.setattr(pbf.settings, "alpaca_key_id", "kid")
    monkeypatch.setattr(pbf.settings, "alpaca_secret_key", "sk")
    _run_main(monkeypatch, tmp_path, display=True, batch_fn=fake_batch,
              tiingo_fn=fake_tiingo, alpaca_fn=fail_alpaca)

    # The stale ticker was fetched with its ~10-day tail window anchored at
    # its last cached bar; the cold ticker went full-range in the same wave.
    windows = {tuple(s): (st, en) for s, st, en in batch_calls}
    aapl_windows = [v for k, v in windows.items() if k == ("AAPL",)]
    assert aapl_windows, "AAPL tail fetch missing"
    assert aapl_windows[0][0] == "2026-11-10"  # 2026-11-20 minus 10 days

    # Per-ticker parquet schema unchanged (date + adjClose) AND history kept.
    df = pd.read_parquet(pdir / "AAPL.parquet")
    assert list(df.columns) == ["date", "adjClose"]
    assert df["date"].min() == pd.Timestamp("2026-11-01")  # old cache survived
    assert df["date"].max() == pd.Timestamp("2026-12-08")  # tail appended
    assert df.loc[df["date"] == "2026-11-20", "adjClose"].iloc[0] == 231.0

    # Wide display panel written, column per ticker.
    px = pd.read_parquet(tmp_path / "cache" / "phase_b_prices_display.parquet")
    assert list(px.columns) == ["AAPL", "MSFT"]
    assert px["AAPL"].notna().any() and px["MSFT"].notna().any()


def test_display_main_falls_back_to_tiingo_when_batch_empty(monkeypatch, tmp_path) -> None:
    pdir = tmp_path / "cache" / "prices"
    _seed_cache(pdir, "AAPL", ["2026-11-20"], [231.0])

    def empty_batch(syms, start, end, kid, sk):
        return {}  # kernel failure mode: provider outage / non-200

    tiingo_calls: list[tuple[list[str], str]] = []

    def fake_tiingo(syms, start, end, key):
        tiingo_calls.append((list(syms), start))
        return {t: pd.Series([1.0], index=pd.DatetimeIndex(["2026-12-08"]), name=t)
                for t in syms}

    def fail_alpaca(*_a, **_k):
        raise AssertionError("serial Alpaca must not run when Tiingo resolved all")

    monkeypatch.setattr(pbf.settings, "tiingo_api_key", "k")
    monkeypatch.setattr(pbf.settings, "alpaca_key_id", "kid")
    monkeypatch.setattr(pbf.settings, "alpaca_secret_key", "sk")
    _run_main(monkeypatch, tmp_path, display=True, batch_fn=empty_batch,
              tiingo_fn=fake_tiingo, alpaca_fn=fail_alpaca)

    # Existing serial chain intact: every missing symbol went to Tiingo (full
    # range — the fallback must not inherit the tail window). One BATCH (20)
    # carries both tickers, so exactly one serial Tiingo call covers them.
    assert len(tiingo_calls) == 1
    assert tiingo_calls[0][0] == ["AAPL", "MSFT"]
    assert tiingo_calls[0][1] == pbf.START
    px = pd.read_parquet(tmp_path / "cache" / "phase_b_prices_display.parquet")
    assert list(px.columns) == ["AAPL", "MSFT"]


def test_frozen_path_never_enters_batch_chain(monkeypatch, tmp_path) -> None:
    def fail_batch(*_a, **_k):
        raise AssertionError("frozen path must keep the serial Tiingo-first chain")

    tiingo_calls: list[str] = []

    def fake_tiingo(syms, start, end, key):
        tiingo_calls.append(start)
        return {t: pd.Series([1.0], index=pd.DatetimeIndex([pbf.END]), name=t) for t in syms}

    def fail_alpaca(*_a, **_k):
        raise AssertionError("frozen path must resolve via Tiingo stub alone")

    monkeypatch.setattr(pbf.settings, "tiingo_api_key", "k")
    monkeypatch.setattr(pbf.settings, "alpaca_key_id", None)
    monkeypatch.setattr(pbf.settings, "alpaca_secret_key", None)
    _run_main(monkeypatch, tmp_path, display=False, batch_fn=fail_batch,
              tiingo_fn=fake_tiingo, alpaca_fn=fail_alpaca)

    # Frozen path: full 2011..END range, serial Tiingo first — unchanged.
    # Both tickers ride one BATCH, so exactly one serial call at START.
    assert tiingo_calls == [pbf.START]
    px = pd.read_parquet(tmp_path / "cache" / "phase_b_prices.parquet")
    assert list(px.columns) == ["AAPL", "MSFT"]
