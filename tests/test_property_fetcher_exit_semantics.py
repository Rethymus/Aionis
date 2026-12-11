"""PBT module — PBT-29 fetcher exit-code semantics (INV-05, fix wave F1a).

Registry: reports/design/2026-12-10-pbt-registry-draft.md PBT-29 (class H,
pin status 【无钉(HEAD)→in-flight】; ranked #2 in section 15). Historical
wound: seven nightly fetchers could TOTAL-fail (upstream outage / silent
migration) yet still exit 0 — the lane's ``persistent_soft_fails`` only
counts nonzero exits, so the Oct-2026 Global X WordPress→Vercel migration
ran ~2 months with an all-green chain (theme_etfs silent until found by
hand on 2026-12-10). Fix landed in 4795bffb2a (F1a): all eight fetchers
(theme_etfs/ark/cot/ape_wisdom/market_prices/stakes13g/form13f/form13f_dir)
grew ``main()->int`` with per-fetcher total-failure criteria. The OK paths
are pinned by the nightly lane's own runs; THIS module bombs the criteria
boundaries, because the failure criteria are exactly what regressed.

Property statements held under random failure/row matrices (three-way
semantics — 全败必红 / 合法无数据必绿 / 部分成功必绿):
  P1 TOTAL-FAILURE-RED — whenever expected data exists upstream but EVERY
     source unit (fund / year / manager / filer / board) failed, ``main()``
     returns nonzero (the lane then records a soft-fail).
  P2 LEGITIMATE-NO-DATA-GREEN — a source that is reachable but genuinely
     serves nothing to fetch (new-year head before CFTC's first release,
     weekend/holiday VIX tail refresh merging +0 observations, a crawled
     window with zero 13G filings) keeps exit 0 — never a false alarm.
  P3 PARTIAL-SUCCESS-GREEN — any partial failure (k<N units failed, k>0
     succeeded) keeps exit 0 with per-unit disclosure; the lane must not
     go red for honest per-fund/day skips.
Per-fetcher criteria under test (each lifted from the F1a diffs):
  theme_etfs / ark      — ``n_fail and n_ok == 0`` over the fund map
                          (all-fund failure matrix; per-fund error rows
                          write NO dated snapshot — snapshot count == n_ok)
  cot                   — all years raise→1; reachable-but-0-rows→0;
                          rows-but-0-matched-markets (CFTC rename/schema
                          drift)→1; partial years + any match→0
  market_prices         — transport raise→1; cache not written→1;
                          0-observation cache→1; weekend tail refresh with
                          +0 new obs→0; tail refresh adding obs→0
  stakes13g             — ``days > 0 and ok == 0`` (total EDGAR outage)→1;
                          ok>0 with zero parsed rows→0
  form13f               — 0/N managers yielded holdings→1 (and a seeded
                          prior aggregate is retained byte-identical);
                          k>0 managers→0 (honest registry shrink drops
                          non-registry rows)
  form13f_dir           — 0 filers across the whole annual cycle→1;
                          N>0 filers→0
  ape_wisdom            — transport raise→1; empty board envelope→1
                          (a live board is structurally non-empty);
                          N>0 rows→0

Mechanics: every module-level fetch function is patched via
``unittest.mock.patch.object`` INSIDE each example (ExitStack + try/finally
scope, so no state leaks across examples and no hypothesis function-scoped
fixture health check fires); output paths (OUT/OUT_DIR/VIX_CACHE) are
redirected to fresh per-example scratch dirs under a module-scoped tmp
root. Zero network, zero real ``data/`` or ``runs/`` touches.
H6-compatible via the deterministic profile in tests/conftest.py
(derandomize=True).
"""
from __future__ import annotations

import json
import os
import sys
import types
from contextlib import ExitStack
from datetime import date, timedelta
from itertools import count
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest
from hypothesis import given
from hypothesis import strategies as st

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(_SCRIPTS))

import ape_wisdom_fetch as aw
import ark_holdings_fetch as ark
import cot_fetch as cot
import form13f_dir_fetch as fd
import form13f_fetch as ff
import market_prices_fetch as mp
import stakes13g_fetch as sg
import theme_etfs_fetch as theme

# ---------------------------------------------------------------------------
# per-example scratch plumbing (module-scoped root, fresh leaf per example)
# ---------------------------------------------------------------------------
_EXAMPLE = count()


@pytest.fixture(scope="module")
def scratch_root(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("pbt29_fetcher_scratch")


def _fresh_dir(root: Path, prefix: str) -> Path:
    d = root / f"{prefix}-{next(_EXAMPLE)}"
    d.mkdir(parents=True)
    return d


class _FakeResp:
    """Minimal ``requests.Response`` stand-in for _tail_refresh's contract."""

    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._payload


# ---------------------------------------------------------------------------
# 1+2. theme_etfs / ark — the all-fund failure matrix (n_fail and n_ok == 0)
# ---------------------------------------------------------------------------
def _fund_matrix(draw, registry) -> dict:
    n_funds = draw(st.integers(min_value=2, max_value=len(registry)))
    n_fail = draw(st.integers(min_value=0, max_value=n_funds))
    n_rows = draw(st.integers(min_value=1, max_value=6))
    skipped = draw(st.integers(min_value=0, max_value=4))
    fetched: dict = {}
    for i, tick in enumerate(list(registry)[:n_funds]):
        if i < n_fail:
            fetched[tick] = {"error": f"HTTPError 503 (fund {tick}, case {i})"}
        else:
            fetched[tick] = {
                "as_of": "2026-12-10",
                "text": f"ticker,weight\n{tick}LEG,1.0\n",
                "skipped": skipped,
                "rows": [f"row{j}" for j in range(n_rows)],
            }
    return fetched


def _run_fund_fetcher(module, fetched: dict, out_dir: Path) -> int:
    with ExitStack() as stack:
        stack.enter_context(patch.object(module, "fetch_all", return_value=fetched))
        stack.enter_context(patch.object(module, "OUT_DIR", out_dir))
        return module.main()


@st.composite
def _theme_case(draw) -> dict:
    return _fund_matrix(draw, theme.FUND_DEFS)


@given(fetched=_theme_case())
def test_property_theme_etfs_exit_three_way(scratch_root: Path, fetched: dict) -> None:
    """PBT-29 P1/P3: 0/N funds refreshed → exit 1; any partial success → 0;
    failed funds must not land a dated snapshot (snapshot count == n_ok)."""
    n_fail = sum(1 for res in fetched.values() if "error" in res)
    n_ok = len(fetched) - n_fail
    out_dir = _fresh_dir(scratch_root, "theme")
    rc = _run_fund_fetcher(theme, fetched, out_dir)
    assert rc == (1 if (n_fail and n_ok == 0) else 0)
    assert len(list(out_dir.glob("*.csv"))) == n_ok


@st.composite
def _ark_case(draw) -> dict:
    return _fund_matrix(draw, ark.FUND_CSV_URLS)


@given(fetched=_ark_case())
def test_property_ark_exit_three_way(scratch_root: Path, fetched: dict) -> None:
    """PBT-29 P1/P3 on ark_holdings: same all-fund matrix, same three-way."""
    n_fail = sum(1 for res in fetched.values() if "error" in res)
    n_ok = len(fetched) - n_fail
    out_dir = _fresh_dir(scratch_root, "ark")
    rc = _run_fund_fetcher(ark, fetched, out_dir)
    assert rc == (1 if (n_fail and n_ok == 0) else 0)
    assert len(list(out_dir.glob("*.csv"))) == n_ok


def test_theme_etfs_total_outage_anchor_is_red(tmp_path: Path) -> None:
    """Historical counterexample anchor (Oct-2026 Global X migration: 0/10
    funds, exit 0 for ~2 months). An all-fail map MUST exit 1 — RED on the
    pre-F1a code, where ``main()`` returned None (``sys.exit(None)`` = 0)."""
    fetched = {tick: {"error": "HTTPError 503"} for tick in theme.FUND_DEFS}
    out_dir = tmp_path / "theme"
    out_dir.mkdir()
    assert _run_fund_fetcher(theme, fetched, out_dir) == 1
    assert not list(out_dir.glob("*.csv"))


# ---------------------------------------------------------------------------
# 3. cot — year-failure matrix vs legitimate new-year head vs schema drift
# ---------------------------------------------------------------------------
def _cot_year_frame(mode: str) -> pd.DataFrame:
    if mode == "empty":
        return pd.DataFrame()
    name = (
        "GOLD - COMMODITY EXCHANGE INC."
        if mode == "matched"
        else "RENAMED WIDGET FUTURE - SOMEWHERE EXCHANGE"
    )
    return pd.DataFrame({
        cot.DATE_C: ["2026-06-05"],
        cot.NAME_C: [name],
        cot.LONG_C: [1012],
        cot.SHORT_C: [431],
    })


@st.composite
def _cot_modes(draw) -> list[str]:
    return draw(st.lists(
        st.sampled_from(["raise", "empty", "unmatched", "matched"]),
        min_size=len(cot.YEARS),
        max_size=len(cot.YEARS),
    ))


@given(modes=_cot_modes())
def test_property_cot_exit_matrix(scratch_root: Path, modes: list[str]) -> None:
    """PBT-29 P1/P2/P3 on cot: all-years-raise → 1 (upstream outage); some
    years reachable but 0 rows served (new-year head) → 0; rows arrived but
    0/10 markets matched (CFTC rename/schema drift) → 1; any matched market
    alongside partial failures → 0 with the matched panel written."""
    out = _fresh_dir(scratch_root, "cot") / "cot_aggregate.parquet"
    cwd = _fresh_dir(scratch_root, "cotcwd")  # keep annual.txt cleanup off-repo
    by_year = dict(zip(cot.YEARS, modes, strict=True))

    def fake_cot_year(year: int, cot_report_type: str = "legacy_fut") -> pd.DataFrame:
        mode = by_year[year]
        if mode == "raise":
            raise RuntimeError(f"cftc.gov down for {year}")
        return _cot_year_frame(mode)

    orig_cwd = os.getcwd()
    with ExitStack() as stack:
        stack.callback(os.chdir, orig_cwd)
        os.chdir(cwd)
        stack.enter_context(patch.object(cot, "cot_year", fake_cot_year))
        stack.enter_context(patch.object(cot, "OUT", out))
        rc = cot.main()

    n_raise = modes.count("raise")
    n_matched = modes.count("matched")
    n_unmatched = modes.count("unmatched")
    expected = 1 if (
        n_raise == len(cot.YEARS) or (n_matched == 0 and n_unmatched > 0)
    ) else 0
    assert rc == expected
    assert out.exists() == (n_matched > 0)
    if n_matched:
        panel = pd.read_parquet(out)
        assert set(panel["market"]) == {"Gold"}


# ---------------------------------------------------------------------------
# 4. market_prices — transport fail / missing & empty cache vs weekend +0 obs
# ---------------------------------------------------------------------------
def _write_vix_cache(path: Path, n_obs: int) -> None:
    """Real weekday observations ending Friday 2026-12-04 (the weekend arms'
    pre-existing cache; the tail refresh runs against 2026-12-06, a Sunday)."""
    obs: list[dict] = []
    day = date(2026, 12, 4)
    while len(obs) < n_obs:
        if day.weekday() < 5:
            obs.append({"date": day.isoformat(), "value": f"{20.0 + len(obs):.2f}"})
        day -= timedelta(days=1)
    obs.reverse()
    path.write_text(json.dumps({"observations": obs}), encoding="utf-8")


@st.composite
def _mp_case(draw) -> tuple:
    mode = draw(st.sampled_from([
        "transport_raise",
        "cache_missing",
        "cache_empty",
        "weekend_zero_merge",
        "weekend_plus_merge",
    ]))
    n_existing = draw(st.integers(min_value=2, max_value=8))
    return mode, n_existing


@given(case=_mp_case())
def test_property_market_prices_exit_arms(scratch_root: Path, case: tuple) -> None:
    """PBT-29 P1/P2 on market_prices: transport failure / cache never
    written / 0-observation cache → exit 1; a weekend tail refresh that
    merges +0 observations (holidays arrive as '.') or adds real days →
    exit 0 with the cache kept honest (last real day preserved)."""
    mode, n_existing = case
    cache = _fresh_dir(scratch_root, "mp") / "alfred_VIXCLS.json"
    if mode in ("weekend_zero_merge", "weekend_plus_merge"):
        _write_vix_cache(cache, n_existing)

    with ExitStack() as stack:
        stack.enter_context(patch.object(mp, "VIX_CACHE", cache))
        stack.enter_context(patch.object(
            mp, "settings", types.SimpleNamespace(fred_api_key="test-key")))
        if mode == "transport_raise":
            stack.enter_context(patch.object(
                mp, "_policy_get", side_effect=ConnectionError("FRED unreachable")))
        elif mode == "cache_missing":
            ghost = cache.parent / "never_written.json"
            stack.enter_context(patch.object(mp, "fetch_vix_fred", return_value=ghost))
        elif mode == "cache_empty":

            def fake_fetch(api_key: str, cache_path: Path, start: str, end: str) -> Path:
                cache_path.write_text(json.dumps({"observations": []}), encoding="utf-8")
                return cache_path

            stack.enter_context(patch.object(mp, "fetch_vix_fred", side_effect=fake_fetch))
        else:
            fresh = (
                {"observations": [  # weekend/holiday dots — legitimately no new obs
                    {"date": "2026-12-05", "value": "."},
                    {"date": "2026-12-06", "value": "."},
                ]}
                if mode == "weekend_zero_merge"
                else {"observations": [  # overlap day deduped + one genuinely new day
                    {"date": "2026-12-04", "value": "23.10"},
                    {"date": "2026-12-05", "value": "24.70"},
                ]}
            )
            stack.enter_context(patch.object(
                mp, "_policy_get", return_value=_FakeResp(fresh)))
            stack.enter_context(patch.object(mp, "END", "2026-12-06"))
        rc = mp.main()

    assert rc == (0 if mode.startswith("weekend") else 1)
    if mode == "weekend_zero_merge":
        obs = json.loads(cache.read_text(encoding="utf-8"))["observations"]
        assert obs[-1]["date"] == "2026-12-04"
        assert len(obs) == n_existing
    elif mode == "weekend_plus_merge":
        obs = json.loads(cache.read_text(encoding="utf-8"))["observations"]
        assert obs[-1]["date"] == "2026-12-05"
        assert len(obs) == n_existing + 1  # the overlap day was deduped, not duplicated


# ---------------------------------------------------------------------------
# 5. stakes13g — total EDGAR outage vs crawled-fine-but-zero-filings window
# ---------------------------------------------------------------------------
@st.composite
def _sg_case(draw) -> tuple:
    n_days = draw(st.integers(min_value=1, max_value=40))
    n_ok = draw(st.integers(min_value=0, max_value=n_days))
    n_rows = 0 if n_ok == 0 else draw(st.integers(min_value=0, max_value=25))
    start_offset = draw(st.integers(min_value=7, max_value=200))
    return n_days, n_ok, n_rows, start_offset


@given(case=_sg_case())
def test_property_stakes13g_exit_arms(scratch_root: Path, case: tuple) -> None:
    """PBT-29 P1/P2 on stakes13g: every business-day crawler index failed
    (``days > 0 and ok == 0``) → exit 1 and nothing written; a window that
    crawled fine but parsed zero 13G rows → exit 0 (legitimate quiet
    stretch, prior aggregate retained)."""
    n_days, n_ok, n_rows, start_offset = case
    out = _fresh_dir(scratch_root, "sg") / "sc13g_daily_aggregate.json"
    rows = [
        {
            "accession": f"0000999999-26-{i:06d}",
            "form": "SC 13G" if i % 2 == 0 else "SC 13G/A",
            "date": "2026-12-01",
            "target": f"Issuer {i}",
        }
        for i in range(n_rows)
    ]

    def fake_fetch(start, end, cache_dir=None, *, force=False, stats=None):
        if stats is not None:
            stats.update({
                "days": n_days, "ok": n_ok,
                "failed": n_days - n_ok, "cached": 0,
            })
        return rows

    start_iso = (date.today() - timedelta(days=start_offset)).isoformat()
    with ExitStack() as stack:
        stack.enter_context(patch.object(
            sys, "argv", ["stakes13g_fetch.py", "--start", start_iso]))
        stack.enter_context(patch.object(
            sg, "fetch_recent_13g_daily", side_effect=fake_fetch))
        stack.enter_context(patch.object(sg, "OUT", out))
        rc = sg.main()

    assert rc == (1 if (n_days > 0 and n_ok == 0) else 0)
    if n_ok == 0:
        assert not out.exists()
    else:
        assert len(json.loads(out.read_text(encoding="utf-8"))) == n_rows


# ---------------------------------------------------------------------------
# 6. form13f — 0/43 managers vs k>0 (plus prior-aggregate retention)
# ---------------------------------------------------------------------------
def _ok_holdings(cik: int, rows: int) -> pd.DataFrame:
    return pd.DataFrame({
        "cik": [cik] * rows,
        "quarter": ["2026Q3"] * rows,
        "value_usd": [1e6 * (j + 1) for j in range(rows)],
        "issuer": [f"Issuer {j}" for j in range(rows)],
        "title_class": ["COM"] * rows,
    })


@st.composite
def _ff_case(draw) -> tuple:
    k_ok = draw(st.integers(min_value=0, max_value=len(ff.MANAGERS)))
    rows_per = draw(st.integers(min_value=1, max_value=2))
    has_prior = draw(st.booleans())
    return k_ok, rows_per, has_prior


@given(case=_ff_case())
def test_property_form13f_exit_and_retention(scratch_root: Path, case: tuple) -> None:
    """PBT-29 P1/P3 on form13f: 0/N managers yielded holdings → exit 1 and a
    seeded prior aggregate is retained BYTE-IDENTICAL (fail-closed, no
    rewrite); k>0 managers → exit 0 and the final panel is exactly the ok
    managers (ghost rows of vanished registry entries are honestly
    shrunk, never silently leftover)."""
    k_ok, rows_per, has_prior = case
    out = _fresh_dir(scratch_root, "ff") / "form13f_aggregate.parquet"
    prior_bytes: bytes | None = None
    if has_prior:
        prior = pd.DataFrame({
            "cik": [999999001, 999999002],
            "quarter": ["2026Q3", "2026Q3"],
            "value_usd": [5.0e5, 7.0e5],
            "issuer": ["Ghost A", "Ghost B"],
        })
        out.parent.mkdir(parents=True, exist_ok=True)
        prior.to_parquet(out, index=False)
        prior_bytes = out.read_bytes()
    ok_ciks = list(ff.MANAGERS)[:k_ok]

    def fake_fetch(cik, name, quarters=2):
        if cik in ok_ciks:
            return _ok_holdings(cik, rows_per)
        return pd.DataFrame()

    with ExitStack() as stack:
        stack.enter_context(patch.object(
            ff, "fetch_manager_holdings", side_effect=fake_fetch))
        stack.enter_context(patch.object(ff, "OUT", out))
        rc = ff.main()

    assert rc == (1 if k_ok == 0 else 0)
    if k_ok == 0:
        if has_prior:
            assert out.read_bytes() == prior_bytes
        else:
            assert not out.exists()
    else:
        panel = pd.read_parquet(out)
        assert set(panel["cik"]) == set(ok_ciks)


# ---------------------------------------------------------------------------
# 7. form13f_dir — full-cycle zero filers (EFTS freeze signature) vs live
# ---------------------------------------------------------------------------
@st.composite
def _fd_case(draw) -> tuple:
    n_filers = draw(st.integers(min_value=0, max_value=50))
    n_amend = draw(st.integers(min_value=0, max_value=n_filers))
    return n_filers, n_amend


@given(case=_fd_case())
def test_property_form13f_dir_exit_arms(scratch_root: Path, case: tuple) -> None:
    """PBT-29 P1/P2 on form13f_dir: 0 filers across the whole annual cycle →
    exit 1 (EFTS freeze / schema drift — thousands exist every quarter);
    N>0 filers → exit 0 with the directory written faithfully."""
    n_filers, n_amend = case
    out = _fresh_dir(scratch_root, "fd") / "form13f_dir.parquet"

    def fake_fetch(quarters):
        if n_filers == 0:
            return pd.DataFrame()
        return pd.DataFrame({
            "cik": [1000000 + i for i in range(n_filers)],
            "n_filings": [1 + (i % 3) for i in range(n_filers)],
            "n_amendments": [1 if i < n_amend else 0 for i in range(n_filers)],
            "latest_filed": ["2026-08-15"] * n_filers,
        })

    with ExitStack() as stack:
        stack.enter_context(patch.object(
            fd, "fetch_filer_directory", side_effect=fake_fetch))
        stack.enter_context(patch.object(fd, "OUT", out))
        rc = fd.main()

    assert rc == (1 if n_filers == 0 else 0)
    assert out.exists() == (n_filers > 0)
    if n_filers:
        panel = pd.read_parquet(out)
        assert int((panel["n_amendments"] > 0).sum()) == n_amend


# ---------------------------------------------------------------------------
# 8. ape_wisdom — transport fail / empty envelope vs live board
# ---------------------------------------------------------------------------
@st.composite
def _aw_case(draw) -> tuple:
    mode = draw(st.sampled_from(["raise", "rows"]))
    n_rows = draw(st.integers(min_value=0, max_value=30))
    count_declared = draw(st.integers(min_value=0, max_value=60))
    pages = draw(st.integers(min_value=1, max_value=5))
    served = draw(st.integers(min_value=1, max_value=pages))
    return mode, n_rows, count_declared, pages, served


@given(case=_aw_case())
def test_property_ape_wisdom_exit_arms(scratch_root: Path, case: tuple) -> None:
    """PBT-29 P1/P2 on ape_wisdom: transport raise → exit 1; an EMPTY
    trending-stocks envelope → exit 1 (a live board is structurally
    non-empty — the silent-degradation signature); N>0 rows → exit 0 with
    the payload written and the declared count disclosed verbatim."""
    mode, n_rows, count_declared, pages, served = case
    out = _fresh_dir(scratch_root, "aw") / "ape_wisdom_stocks.json"
    rows = [
        {"ticker": f"T{i}", "mentions": i, "rank": i + 1} for i in range(n_rows)
    ]

    def fake_fetch():
        if mode == "raise":
            raise ConnectionError("apewisdom unreachable")
        return {
            "rows": rows,
            "count": count_declared,
            "pages": pages,
            "served_pages": served,
            "pagination_ok": True,
            "probe": {"coins": "ok", "etfs": "ok"},
        }

    with ExitStack() as stack:
        stack.enter_context(patch.object(
            aw, "fetch_trending_stocks", side_effect=fake_fetch))
        stack.enter_context(patch.object(aw, "OUT", out))
        rc = aw.main()

    assert rc == (1 if (mode == "raise" or n_rows == 0) else 0)
    wrote = out.exists()
    assert wrote == (mode == "rows" and n_rows > 0)
    if wrote:
        payload = json.loads(out.read_text(encoding="utf-8"))
        assert payload["count"] == count_declared
        assert len(payload["rows"]) == n_rows
