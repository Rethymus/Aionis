"""Hermetic tests for the CI-refresh export guard (``_safe_export``).

The daily ``refresh-terminal-data`` workflow runs on a fresh checkout where the
gitignored ``runs/*.parquet`` / ``runs/*.json`` research artifacts are absent.
``_safe_export`` is the guard that lets the refresh skip a missing source
(preserving the tracked JSON) instead of crashing the whole export. These tests
lock its contract: pass-through on success, silent skip on FileNotFoundError,
and — critically — re-raise of any other exception so genuine bugs still surface.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

# export_terminal_data.py uses a sibling import (``import export_quarto_data``),
# so it must be imported with scripts/ on sys.path — exactly how the cron runs it.
_SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import export_terminal_data as etd


def test_safe_export_returns_wrapped_value_on_success() -> None:
    # Arrange
    def _ok(a: int, b: int) -> int:
        return a + b

    # Act
    out = etd._safe_export("ok", _ok, 2, 3)

    # Assert
    assert out == 5


def test_safe_export_swallows_filenotfound_and_returns_none() -> None:
    # Arrange — an exporter whose source artifact is missing on a fresh checkout.
    def _missing() -> None:
        raise FileNotFoundError("runs/ic_noise_floor_survey.json")

    # Act + Assert: must not raise, must return None (tracked JSON is left alone).
    assert etd._safe_export("sigma_survey", _missing) is None


def test_safe_export_reraises_non_filenotfound_exceptions() -> None:
    # Arrange — a genuine bug (KeyError) must NOT be swallowed; only missing
    # artifacts are skipped. This is the guard against hiding real exporter bugs.
    def _buggy() -> None:
        raise KeyError("malformed payload")

    # Act + Assert
    with pytest.raises(KeyError):
        etd._safe_export("buggy", _buggy)


def test_safe_export_forwards_keyword_arguments() -> None:
    # Arrange
    def _fn(*, x: int, y: int) -> int:
        return x * y

    # Act + Assert
    assert etd._safe_export("kw", _fn, x=3, y=4) == 12


# --- _build_news_theme wiring (GDELT cache → news_sentiment panel block) -----


def _gdelt_cache(series: list[dict]) -> dict:
    return {
        "source": "GDELT Doc 2.0 timelinetone",
        "series": series,
        "n_months": len(series),
    }


def test_build_news_theme_live_when_cache_has_series(tmp_path) -> None:
    cache = tmp_path / "gdelt_news_sentiment.json"
    cache.write_text(
        json.dumps(
            _gdelt_cache(
                [
                    {"month": "2017-04", "tone": -4.0, "volume": 1000, "n": 3},
                    {"month": "2017-05", "tone": -2.0, "volume": 1100, "n": 3},
                    {"month": "2017-06", "tone": 1.5, "volume": 1200, "n": 3},
                ]
            )
        )
    )
    news = etd._build_news_theme(cache)
    assert news["status"] == "live"
    assert news["key"] == "news_sentiment"
    signals = {s["name"]: s["value"] for s in news["signals"]}
    assert signals["tone_latest"] == 1.5
    assert signals["tone_mean"] == round((-4.0 + -2.0 + 1.5) / 3, 3)
    assert signals["tone_min"] == -4.0
    assert signals["volume_latest"] == 1200
    assert signals["n_months"] == 3
    assert [p["month"] for p in news["series"]] == ["2017-04", "2017-05", "2017-06"]
    assert "2017-04" in news["headline"] and "2017-06" in news["headline"]


def test_build_news_theme_honest_when_cache_absent(tmp_path) -> None:
    # Cold CI checkout: cache missing → honest "建设中" state, NOT an exception
    # and NOT an empty live block. The tracked panel is preserved.
    news = etd._build_news_theme(tmp_path / "does_not_exist.json")
    assert news["status"] == "forward_only"
    assert news["signals"] == [] and news["series"] == []
    assert "建设中" in news["headline"]


def test_build_news_theme_honest_on_malformed_cache(tmp_path) -> None:
    cache = tmp_path / "gdelt_news_sentiment.json"
    cache.write_text("{not valid json")
    news = etd._build_news_theme(cache)
    assert news["status"] == "forward_only"
    assert news["signals"] == []


def test_build_news_theme_honest_on_empty_series(tmp_path) -> None:
    cache = tmp_path / "gdelt_news_sentiment.json"
    cache.write_text(json.dumps(_gdelt_cache([])))
    news = etd._build_news_theme(cache)
    assert news["status"] == "forward_only"
    assert news["signals"] == []


def test_build_news_theme_sparkline_caps_at_24_months(tmp_path) -> None:
    # 30 months of history → sparkline keeps only the last 24 (signals still
    # summarize the full window).
    series = [
        {"month": f"20{17 + i // 12}-{(i % 12) + 1:02d}", "tone": -1.0, "volume": 100, "n": 1}
        for i in range(30)
    ]
    cache = tmp_path / "gdelt_news_sentiment.json"
    cache.write_text(json.dumps(_gdelt_cache(series)))
    news = etd._build_news_theme(cache)
    assert len(news["series"]) == 24
    signals = {s["name"]: s["value"] for s in news["signals"]}
    assert signals["n_months"] == 30  # full history in signals


def test_refresh_news_sentiment_only_updates_news_preserves_others(tmp_path) -> None:
    # Panel-absent path: refresh ONLY news_sentiment; panel-dependent themes
    # (price/risk) keep their committed values verbatim. Locks the fix for the
    # '新闻情绪数据没有体现' root cause (the panel gate froze news_sentiment at
    # 'forward_only' even after the GDELT fetch succeeded).
    themes = tmp_path / "themes.json"
    payload = {
        "status": "ok",
        "as_of_date": "2026-07-31",
        "methodology": "frozen",
        "themes": [
            {"key": "price", "status": "live", "signals": [{"name": "momentum", "value": 0.3}]},
            {"key": "news_sentiment", "status": "forward_only", "signals": [], "series": []},
            {"key": "risk", "status": "live", "signals": [{"name": "downside_beta", "value": 1.2}]},
        ],
    }
    themes.write_text(json.dumps(payload))
    gdelt = tmp_path / "gdelt_news_sentiment.json"
    gdelt.write_text(
        json.dumps(
            _gdelt_cache(
                [
                    {"month": "2017-04", "tone": -4.0, "volume": 1000, "n": 3},
                    {"month": "2017-05", "tone": -2.0, "volume": 1100, "n": 3},
                    {"month": "2017-06", "tone": 1.5, "volume": 1200, "n": 3},
                ]
            )
        )
    )

    status = etd._refresh_news_sentiment_only(themes, gdelt)

    assert status == "live"
    result = json.loads(themes.read_text())
    news = next(t for t in result["themes"] if t["key"] == "news_sentiment")
    assert news["status"] == "live"
    assert len(news["signals"]) > 0  # tone populated from the GDELT cache
    # Panel-dependent themes UNCHANGED (verbatim):
    price = next(t for t in result["themes"] if t["key"] == "price")
    assert price["signals"] == [{"name": "momentum", "value": 0.3}]
    risk = next(t for t in result["themes"] if t["key"] == "risk")
    assert risk["signals"] == [{"name": "downside_beta", "value": 1.2}]
    # Top-level metadata preserved:
    assert result["as_of_date"] == "2026-07-31"
    assert result["methodology"] == "frozen"


def test_refresh_news_sentiment_only_returns_empty_when_no_themes_file(tmp_path) -> None:
    # No committed themes.json → nothing to partially refresh → '' (caller skips).
    status = etd._refresh_news_sentiment_only(tmp_path / "absent.json", tmp_path / "gdelt.json")
    assert status == ""


# --- smart_money retain-merge (EFTS historical absent, daily index present) ---


class TestRefreshSmartMoneyRecentOnly:
    """_refresh_smart_money_recent_only: retain finite history, refresh the live window.

    The EFTS historical (2015→2024-12) is closed and lives only in the committed
    JSON; on a fresh CI checkout only the EDGAR daily index exists. The helper
    must refresh recent_filings/latest_date/2025+ yearly from the daily index
    while retaining pre-2025 aggregates verbatim.
    """

    def _committed(self, path) -> None:
        import json
        payload = {
            "methodology": "x",
            "recent_filings": [
                {"filer": "ACTIVIST A", "target": "Old Target", "ticker": "TGT",
                 "date": "2026-08-07", "form": "SC 13D", "is_amendment": False, "url": "u1"},
                {"filer": "HIST FUND", "target": "2019 Target", "ticker": "OLD",
                 "date": "2019-03-01", "form": "SC 13D", "is_amendment": False, "url": "u2"},
            ],
            "active_filers": [{"filer": "HIST FUND", "count": 12}],
            "total_filings": 180,
            "latest_date": "2026-08-07",
            "yearly": [
                {"year": 2023, "filings": 10},
                {"year": 2024, "filings": 20},
                {"year": 2025, "filings": 100},
                {"year": 2026, "filings": 50},
            ],
        }
        path.write_text(json.dumps(payload, ensure_ascii=False))

    def _daily(self, path) -> None:
        import json
        # Rows carry `accession` (the dedup key since the 2026-08-20 rewrite:
        # the daily index lists a filing under every covered company, so rows
        # are grouped per accession). "u1" matches the committed row's url so
        # the overlap collapses to one row.
        path.write_text(json.dumps([
            {"target": "Old Target", "date": "2026-08-07", "url": "u1",
             "accession": "u1", "form": "SC 13D"},
            {"target": "3i, LP", "date": "2026-08-14", "url": "u3",
             "accession": "u3", "form": "SC 13D"},
            {"target": "Fresh Co", "date": "2026-08-13", "url": "u4",
             "accession": "u4", "form": "SC 13D/A", "is_amendment": True},
            {"target": "2025 Co", "date": "2025-06-01", "url": "u5",
             "accession": "u5", "form": "SC 13D"},
        ], ensure_ascii=False))

    def test_refreshes_live_window_and_retains_history(self, tmp_path):
        committed = tmp_path / "smart_money.json"
        daily = tmp_path / "sc13d_daily_aggregate.json"
        self._committed(committed)
        self._daily(daily)

        out = etd._refresh_smart_money_recent_only(committed, daily)

        assert out is not None
        assert out["latest_date"] == "2026-08-14"
        dates = [r["date"] for r in out["recent_filings"]]
        assert dates == sorted(dates, reverse=True)
        # overlap row appears once; fresh daily rows present
        keys = [(r["date"], r["target"]) for r in out["recent_filings"]]
        assert keys.count(("2026-08-07", "Old Target")) == 1
        assert ("2026-08-14", "3i, LP") in keys
        assert ("2026-08-13", "Fresh Co") in keys
        # historical aggregates retained verbatim
        assert out["active_filers"] == [{"filer": "HIST FUND", "count": 12}]
        by_year = {e["year"]: e["filings"] for e in out["yearly"]}
        assert by_year[2023] == 10 and by_year[2024] == 20  # pre-cutoff retained
        # replaced from daily (overlap row counted once)
        assert by_year[2025] == 1 and by_year[2026] == 3
        assert out["total_filings"] == sum(by_year.values())
        assert "snapshot_ts" in out

    def test_returns_none_when_either_input_absent(self, tmp_path):
        committed = tmp_path / "smart_money.json"
        daily = tmp_path / "sc13d_daily_aggregate.json"
        self._committed(committed)
        assert etd._refresh_smart_money_recent_only(committed, daily) is None
        self._daily(daily)
        assert etd._refresh_smart_money_recent_only(tmp_path / "absent.json", daily) is None

    def test_returns_none_on_empty_daily(self, tmp_path):
        committed = tmp_path / "smart_money.json"
        daily = tmp_path / "sc13d_daily_aggregate.json"
        self._committed(committed)
        daily.write_text("[]")
        assert etd._refresh_smart_money_recent_only(committed, daily) is None


# --- degenerate-output retain guards (2026-08-22; the 7-panel incident) ------
# A local run without the gitignored price-panel caches made the calibration
# degenerate and five exporters wrote empty shells over live committed panels
# (picks 20→0, stock_universe 1421→0, ...). The guards SKIP-and-retain instead.
# These tests lock each guard with monkeypatched degenerate inputs.


def _fake_oos_df():
    import pandas as pd

    return pd.DataFrame(
        {
            "date": ["2026-08-03", "2026-06-30"],
            "ticker": ["X", "Y"],
            "region": ["cn", "us"],
            "score": [1.0, -1.0],
        }
    )


def _degenerate_calibration():
    return {
        "regions": {},
        "latest_date": "2026-08-03",
        "method": "platt",
        "walk_forward": False,
    }


def test_picks_retains_committed_when_calibration_degenerate(
    tmp_path, monkeypatch, capsys
):
    import pandas as pd

    from aionis.eval import score_calibration

    web = tmp_path / "web"
    web.mkdir()
    (web / "picks.json").write_text(json.dumps([{"ticker": "KEPT"}]))
    # 2026-12-10 monolith split wave-2: export_picks moved to export/panels_picks.py
    # and reads its OWN module global — patch that binding; the facade attr is
    # kept in sync for the split's re-export surface.
    monkeypatch.setattr(etd, "WEB", web)
    monkeypatch.setattr("export.panels_picks.WEB", web)
    monkeypatch.setattr(pd, "read_parquet", lambda *_a, **_k: _fake_oos_df())
    monkeypatch.setattr(
        etd, "_load_ticker_metadata", lambda: pd.DataFrame()
    )
    monkeypatch.setattr(
        "export.panels_picks._load_ticker_metadata", lambda: pd.DataFrame()
    )
    monkeypatch.setattr(
        score_calibration,
        "calibrate_latest_month",
        lambda *_a, **_k: _degenerate_calibration(),
    )

    result = etd.export_picks()

    assert result is None  # main() then skips export_metrics too
    assert json.loads((web / "picks.json").read_text()) == [{"ticker": "KEPT"}]
    assert not (web / "shorts.json").exists()
    assert "SKIP picks" in capsys.readouterr().out


def test_model_health_retains_committed_when_degenerate(
    tmp_path, monkeypatch, capsys
):
    import pandas as pd

    from aionis.eval import model_drift

    web = tmp_path / "web"
    web.mkdir()
    (web / "model_health.json").write_text(
        json.dumps({"status": "ok", "regions": {"us": {"psi": 0.1}}})
    )
    # 2026-12-10 monolith split wave-2: export_model_health moved to
    # export/panels_picks.py and reads its OWN module global — patch that
    # binding; the facade attr is kept in sync for the re-export surface.
    monkeypatch.setattr(etd, "WEB", web)
    monkeypatch.setattr("export.panels_picks.WEB", web)
    monkeypatch.setattr(pd, "read_parquet", lambda *_a, **_k: _fake_oos_df())
    monkeypatch.setattr(
        model_drift, "drift_summary", lambda *_a, **_k: {"psi": {}}
    )

    etd.export_model_health()

    assert json.loads((web / "model_health.json").read_text())["regions"]
    assert "SKIP model_health" in capsys.readouterr().out


def test_calibration_reliability_retains_committed_when_degenerate(
    tmp_path, monkeypatch, capsys
):
    import pandas as pd

    from aionis.eval import score_calibration

    web = tmp_path / "web"
    web.mkdir()
    (web / "calibration_reliability.json").write_text(
        json.dumps({"status": "ok", "regions": {"us": {"ece": 0.03}}})
    )
    # 2026-12-10 monolith split wave-2: export_calibration_reliability moved to
    # export/panels_picks.py and reads its OWN module global — patch that
    # binding; the facade attr is kept in sync for the re-export surface.
    monkeypatch.setattr(etd, "WEB", web)
    monkeypatch.setattr("export.panels_picks.WEB", web)
    monkeypatch.setattr(pd, "read_parquet", lambda *_a, **_k: _fake_oos_df())
    monkeypatch.setattr(
        score_calibration,
        "calibrate_walk_forward",
        lambda *_a, **_k: {"per_month": []},
    )

    etd.export_calibration_reliability()

    assert json.loads((web / "calibration_reliability.json").read_text())[
        "regions"
    ]
    assert "SKIP calibration_reliability" in capsys.readouterr().out


def test_stock_universe_retains_committed_when_degenerate(
    tmp_path, monkeypatch, capsys
):
    import pandas as pd

    from aionis.eval import score_calibration

    web = tmp_path / "web"
    web.mkdir()
    (web / "stock_universe.json").write_text(
        json.dumps({"status": "ok", "stocks": [{"ticker": "KEPT"}]})
    )
    monkeypatch.setattr(etd, "WEB", web)
    monkeypatch.setattr("export.panels_filings.WEB", web)
    monkeypatch.setattr(pd, "read_parquet", lambda *_a, **_k: _fake_oos_df())
    monkeypatch.setattr(
        etd, "_load_ticker_metadata", lambda: pd.DataFrame()
    )
    monkeypatch.setattr(
        "export.panels_filings._load_ticker_metadata", lambda: pd.DataFrame()
    )
    monkeypatch.setattr(
        score_calibration,
        "calibrate_latest_month",
        lambda *_a, **_k: _degenerate_calibration(),
    )

    etd.export_stock_universe()

    assert json.loads((web / "stock_universe.json").read_text())["stocks"] == [
        {"ticker": "KEPT"}
    ]
    assert "SKIP stock_universe" in capsys.readouterr().out


def test_sector_breakdown_retains_committed_when_meta_absent(
    tmp_path, monkeypatch, capsys
):
    import pandas as pd

    web = tmp_path / "web"
    web.mkdir()
    (web / "sector_breakdown.json").write_text(
        json.dumps(
            {"status": "ok", "all_sectors": [{"sector": "S1"}], "n_sectors": 1}
        )
    )
    # 2026-12-10 monolith split wave-2: export_sector_breakdown moved to
    # export/panels_picks.py and reads its OWN module globals — patch those
    # bindings; the facade attrs are kept in sync for the re-export surface.
    monkeypatch.setattr(etd, "WEB", web)
    monkeypatch.setattr("export.panels_picks.WEB", web)
    monkeypatch.setattr(pd, "read_parquet", lambda *_a, **_k: _fake_oos_df())
    monkeypatch.setattr(
        etd, "_load_ticker_metadata", lambda: pd.DataFrame()
    )
    monkeypatch.setattr(
        "export.panels_picks._load_ticker_metadata", lambda: pd.DataFrame()
    )

    etd.export_sector_breakdown()

    committed = json.loads((web / "sector_breakdown.json").read_text())
    assert committed["status"] == "ok"  # not clobbered to awaiting_fetch
    assert "SKIP sector_breakdown" in capsys.readouterr().out


def test_form_ipo_retains_committed_when_walk_cache_absent(
    tmp_path, monkeypatch, capsys
):
    """Fresh CI checkout (refresh lane): the aggregate parquet exists (the
    fetch step wrote it) but the walker price cache is absent, so
    load_cache_meta() is empty and the walk ledger (walk_cap etc.) is
    unrecoverable. The exporter must SKIP — the tracked JSON keeps its
    last-committed complete panel — instead of overwriting with a degraded
    one (this exact degradation failed refresh run 33789705188's contract
    gate)."""
    import pandas as pd

    import aionis.ingest.form_ipo_price as fip

    web = tmp_path / "web"
    web.mkdir()
    committed = {
        "status": "ok",
        "requests": {"task_budget": 170, "walk_cap": 150},
    }
    (web / "form_ipo.json").write_text(json.dumps(committed))

    fp = tmp_path / "form_ipo_aggregate.parquet"
    pd.DataFrame({
        "status": ["filed", "priced"],
        "form": ["424B4", "424B4"],
        "filed_date": ["2026-08-20", "2026-08-21"],
    }).to_parquet(fp)
    # 2026-12-10 monolith split wave-3: export_form_ipo moved to
    # export/panels_filings.py and reads its OWN module globals — patch those
    # bindings; the facade attrs are kept in sync for the re-export surface.
    monkeypatch.setattr(etd, "WEB", web)
    monkeypatch.setattr("export.panels_filings.WEB", web)
    monkeypatch.setattr(etd, "_FORM_IPO_PARQUET", fp)
    monkeypatch.setattr("export.panels_filings._FORM_IPO_PARQUET", fp)
    monkeypatch.setattr(fip, "load_cache_meta", lambda *a, **k: {})

    etd.export_form_ipo()

    assert json.loads((web / "form_ipo.json").read_text()) == committed
    assert "SKIP form_ipo: walk cache absent" in capsys.readouterr().out


def test_macro_drivers_retains_committed_when_cache_set_partial(
    tmp_path, monkeypatch, capsys
):
    """A PARTIAL ALFRED cache (alfred_DFF.json absent — the DFF vintage fetch
    is silent best-effort on a fresh CI runner) must not ship an "ok" panel
    missing consumer-required series: refresh run 33818402659 failed the
    contract gate exactly there (fedfunds/real_rate gone, 3 /regime cards
    would silently hide). The exporter skips and the tracked JSON keeps its
    last-committed complete panel."""
    import pandas as pd

    web = tmp_path / "web"
    web.mkdir()
    committed = {
        "status": "ok",
        "series": {"cpi_yoy": [{"month": "2026-07-01", "value": 3.0}]},
    }
    (web / "macro_drivers.json").write_text(json.dumps(committed))

    cache = tmp_path / "cache"
    cache.mkdir()
    idx = pd.date_range("2024-08-01", periods=24, freq="MS")
    for name in ("CPIAUCSL", "PAYEMS", "DTWEXBGS", "T10Y2Y", "UNRATE"):
        (cache / f"alfred_{name}.json").write_text(json.dumps({
            "observations": [
                {"date": d.strftime("%Y-%m-%d"), "value": "100",
                 "realtime_start": "2026-08-01"}
                for d in idx
            ],
        }))
    # alfred_DFF.json deliberately absent → fedfunds/real_rate unrecoverable
    # 2026-12-10 monolith split wave-2: export_macro_drivers moved to
    # export/panels_market.py and reads its OWN module globals — patch those
    # bindings; the facade attrs are kept in sync for the re-export surface.
    monkeypatch.setattr(etd, "WEB", web)
    monkeypatch.setattr("export.panels_market.WEB", web)
    monkeypatch.setattr(etd, "_MACRO_CACHE", cache)
    monkeypatch.setattr("export.panels_market._MACRO_CACHE", cache)

    etd.export_macro_drivers()

    assert json.loads((web / "macro_drivers.json").read_text()) == committed
    out = capsys.readouterr().out
    assert "SKIP macro_drivers" in out and "fedfunds" in out and "real_rate" in out


# --- form4 retain-merge (bounded-breadth fetch, 2026-08-23) -------------------
# A --start-bounded fetch over a WIDER issuer universe must retain the committed
# pre-window yearly history verbatim and disclose the universe widening.


def _fake_form4_parquet(path, year=2026):
    import pandas as pd

    df = pd.DataFrame({
        "filer_name": ["Althoff Judson", "Huang Jensen"],
        "issuer_ticker": ["MSFT", "NVDA"],
        "transaction_date": pd.to_datetime([f"{year}-08-05", f"{year}-07-21"]),
        "buy_or_sell": ["sell", "sell"],
        "shares": [10000, 240000],
        "price_per_share": [487.89, 170.0],
        "accession": ["0000000000-26-000001", "0000000000-26-000002"],
        "filer_cik": [789019, 1045810],
    })
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path)


def _committed_form4(web):
    return {
        "status": "ok",
        "n_issuers": 5,
        "window": "2013-03..2026-08 (16564 txns, 5 issuers)",
        "yearly": [
            {"year": y, "buys": 10, "sells": 1000 + y}
            for y in range(2013, 2027)
        ],
        "methodology": "committed",
    }


def test_form4_retain_merge_keeps_pre_window_years(tmp_path, monkeypatch):
    web = tmp_path / "web" / "src" / "data" / "aionis"
    web.mkdir(parents=True)
    (web / "form4.json").write_text(json.dumps(_committed_form4(web)))
    _fake_form4_parquet(tmp_path / "data" / "cache" / "form4_aggregate.parquet")
    monkeypatch.chdir(tmp_path)
    # 2026-12-10 monolith split wave-2: export_form4 moved to export/panels_picks.py
    # and reads its OWN module global — patch that binding; the facade attr is
    # kept in sync for the split's re-export surface.
    monkeypatch.setattr(etd, "WEB", web)
    monkeypatch.setattr("export.panels_picks.WEB", web)

    etd.export_form4()

    out = json.loads((web / "form4.json").read_text())
    years = [y["year"] for y in out["yearly"]]
    assert years == list(range(2013, 2027))  # 14-year history survives
    # pre-2026 rows retained VERBATIM from the committed panel
    pre = [y for y in out["yearly"] if y["year"] < 2026]
    assert pre == [y for y in _committed_form4(web)["yearly"] if y["year"] < 2026]
    # 2026 recomputed from the fresh parquet (2 sells)
    y26 = next(y for y in out["yearly"] if y["year"] == 2026)
    assert y26 == {"year": 2026, "buys": 0, "sells": 2}
    # counts consistent with merged yearly; window spans committed start
    assert out["buys"] + out["sells"] == sum(y["buys"] + y["sells"] for y in out["yearly"])
    assert out["window"].startswith("2013-03..")
    # The fixture's fresh parquet covers a SMALLER universe than the committed
    # panel (5 -> 2): the merge disclosure must say NARROWED — the direction
    # word is compared, never asserted blindly (a widened/unchanged universe
    # gets its own phrasing in the exporter).
    assert "narrowed from 5 to 2 issuers" in out["methodology"]
    assert "widened" not in out["methodology"]
    # recent rows now carry doc_url (accession present in the fresh parquet)
    assert all(r["doc_url"].startswith("https://www.sec.gov/Archives/") for r in out["recent"])


def test_form4_fresh_write_without_committed(tmp_path, monkeypatch):
    web = tmp_path / "web" / "src" / "data" / "aionis"
    web.mkdir(parents=True)
    _fake_form4_parquet(tmp_path / "data" / "cache" / "form4_aggregate.parquet")
    monkeypatch.chdir(tmp_path)
    # 2026-12-10 monolith split wave-2: export_form4 moved to export/panels_picks.py
    # and reads its OWN module global — patch that binding; the facade attr is
    # kept in sync for the split's re-export surface.
    monkeypatch.setattr(etd, "WEB", web)
    monkeypatch.setattr("export.panels_picks.WEB", web)

    etd.export_form4()

    out = json.loads((web / "form4.json").read_text())
    assert out["status"] == "ok"
    assert [y["year"] for y in out["yearly"]] == [2026]
    assert "widened" not in out["methodology"]  # no merge disclosure needed
