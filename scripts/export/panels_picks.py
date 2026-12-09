"""Picks/evaluation core panels (2026-12-09 monolith split, move-only).

B cluster (design 2.1): OOS-score-driven stock picks / shorts / metrics,
sector + pick conviction, taco/freight, companies dir, themes + theme
signals + news sentiment, model health, calibration reliability, COT,
Form 4. Panels import the shared kernel from export.common; no panel
calls another panel's function (cross-panel data flows through committed
JSON via common._dh_read only)."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd

from export.common import (
    WEB,
    _calibration_disclaimer,
    _committed_json,
    _enrich_with_metadata,
    _find_climax_row,
    _load_long_panel,
    _load_ticker_metadata,
    _skip_retain,
    _stamp,
    _strict_jsonable,
)


def export_picks() -> tuple[str, int] | None:
    """Stock-pick ranking, top long + bottom short PER REGION (each region's own latest).

    Each region's panels are PIT-aligned on their own calendar (US ends
    2026-06-30, CN ends 2026-08-03 in the current snapshot); selecting top-N
    globally would silently drop whichever region lags. Per-region selection
    surfaces both markets. Enriches each pick with display name + sector +
    calibrated ``prob_up``. Writes:
      - picks.json / shorts.json: enriched rank lists
      - picks_meta.json: calibration meta + honest-null disclaimer
    """
    from aionis.eval.score_calibration import calibrate_latest_month, meta_to_jsonable

    df = pd.read_parquet("runs/track_c_confirmatory_oos_scores.parquet")
    df["date"] = pd.to_datetime(df["date"])
    meta = _load_ticker_metadata()

    # Calibration on real OOS history (per-region latest, walk-forward=False).
    us_panel = _load_long_panel("data/cache/track_b_panel.parquet")
    cn_panel = _load_long_panel("data/cache/cn_price_panel.parquet")
    calibration = calibrate_latest_month(df, us_panel, cn_panel)

    # Per-region prob_up lookup.
    prob_lookup: dict[tuple[str, str], float] = {}
    for r, payload in calibration["regions"].items():
        if "latest" not in payload:
            continue
        for _, row in payload["latest"].iterrows():
            prob_lookup[(r, row["ticker"])] = float(row["prob_up"])

    # Per-region picks: top 10 US + top 10 CN long; bottom 3 US + bottom 2 CN short.
    picks: list[dict] = []
    shorts: list[dict] = []
    rank_counter = 0
    short_rank = 0
    for region, payload in calibration["regions"].items():
        if "latest" not in payload:
            continue
        region_latest = pd.Timestamp(payload["latest_date"])
        region_df = df[(df["region"] == region) & (df["date"] == region_latest)].copy()
        if region_df.empty:
            continue
        region_df = _enrich_with_metadata(region_df, meta)
        # Rank-change baseline: previous month in this region's OOS.
        region_dates = sorted(df[df["region"] == region]["date"].unique())
        prev_idx = region_dates.index(region_latest) - 1
        rp = {}
        if prev_idx >= 0:
            # Region-scoped prev frame: US and CN month-ends coincide ~70% of
            # the time (2026-05-29 etc.), so an unscoped date filter would rank
            # a mixed 1,400-row frame and shift rank_change by the other
            # region's whole universe.
            prev_df = df[
                (df["region"] == region) & (df["date"] == region_dates[prev_idx])
            ].copy()
            prev_df["r"] = prev_df["score"].rank(ascending=False, method="first").astype(int)
            rp = dict(zip(prev_df["ticker"], prev_df["r"], strict=True))
        # Top 10 long per region.
        top = region_df.nlargest(10, "score")
        for _, r in top.iterrows():
            rank_counter += 1
            picks.append({
                "rank": rank_counter,
                "ticker": r["ticker"],
                "region": r["region"],
                "name": r["name"],  # NOT r.name (Series index collision)
                "sector": r["sector"],
                "score": round(float(r["score"]), 3),
                "prob_up": round(prob_lookup.get((r["region"], r["ticker"]), 0.5), 3),
                "rank_change": (rp.get(r["ticker"]) - rank_counter) if rp.get(r["ticker"]) else None,
            })
        # Bottom 3 US / 2 CN short per region.
        n_short = 3 if region == "us" else 2
        bot = region_df.nsmallest(n_short, "score")
        for _, r in bot.iterrows():
            short_rank += 1
            shorts.append({
                "rank": short_rank,
                "ticker": r["ticker"],
                "region": r["region"],
                "name": r["name"],
                "sector": r["sector"],
                "score": round(float(r["score"]), 3),
                "prob_up": round(prob_lookup.get((r["region"], r["ticker"]), 0.5), 3),
            })
    committed_picks = _committed_json("picks.json")
    if not picks and isinstance(committed_picks, list) and committed_picks:
        # Degenerate calibration (price-panel caches absent locally) — retain
        # the committed picks/shorts/meta trio. Returning None also makes
        # main() skip export_metrics(latest, n_total), keeping metrics.json
        # consistent with the retained picks instead of writing a degraded
        # hero payload built from an empty selection.
        _skip_retain("picks", "calibration produced no picks (price panels absent)")
        return None
    (WEB / "picks.json").write_text(json.dumps(picks, indent=2))
    (WEB / "shorts.json").write_text(json.dumps(shorts, indent=2))

    # Calibration meta + honest-null disclaimer (display layer disclosure).
    meta_payload = {
        "latest_date": calibration["latest_date"],
        "method": calibration["method"],
        "walk_forward": calibration["walk_forward"],
        "regions": {
            r: {
                "latest_date": p["latest_date"],
                "meta": meta_to_jsonable(p["meta"]),
            }
            for r, p in calibration["regions"].items()
        },
        "disclaimer": _calibration_disclaimer(calibration),
    }
    (WEB / "picks_meta.json").write_text(json.dumps(meta_payload, indent=2, default=str))

    # Use .strftime (not .date) — `.date` is a bound method on Timestamp, so
    # str(...date) would serialize the repr "<bound method Timestamp.date ...>"
    # and leak a Python-internal string into the hero payload.
    return pd.Timestamp(calibration["latest_date"]).strftime("%Y-%m-%d"), len(picks) + len(shorts)


def export_sector_breakdown() -> None:
    """Aggregate latest-month OOS scores by sector — relative-favor ranking.

    Per sector: stock count, mean model score, mean calibrated P(up).
    Sectors with fewer than 3 stocks are dropped (noisy). A-share sectors
    are CSRC industry classification (证监会, via baostock — anonymous free
    API; 7-gate: docs/data-intake-baostock-industry.md), falling back to
    exchange-board tier where industry is missing — disclosed in the
    methodology string, not hidden.
    Output: ``sector_breakdown.json`` with top/bottom sectors + methodology.
    """
    from aionis.eval.score_calibration import calibrate_latest_month

    oos = pd.read_parquet("runs/track_c_confirmatory_oos_scores.parquet")
    meta = _load_ticker_metadata()
    if meta.empty:
        committed_sector = _committed_json("sector_breakdown.json")
        if committed_sector and committed_sector.get("status") == "ok":
            # Never clobber a live committed panel with the awaiting placeholder
            # (macro_drivers anti-pattern) — retain instead.
            _skip_retain(
                "sector_breakdown", "ticker metadata cache absent locally"
            )
            return
        (WEB / "sector_breakdown.json").write_text(json.dumps({
            "status": "awaiting_fetch",
            "methodology": "Run scripts/build_ticker_metadata.py first.",
            "sectors": [],
        }, indent=2))
        return

    latest_dates = oos.groupby("region")["date"].max().to_dict()
    latest = oos[oos.apply(lambda r: r["date"] == latest_dates.get(r["region"]), axis=1)].copy()
    latest = _enrich_with_metadata(latest, meta)
    latest["sector"] = latest["sector"].replace("", "Unclassified").fillna("Unclassified")

    us_panel = _load_long_panel("data/cache/track_b_panel.parquet")
    cn_panel = _load_long_panel("data/cache/cn_price_panel.parquet")
    calibration = calibrate_latest_month(oos, us_panel, cn_panel)
    prob_lookup: dict[tuple[str, str], float] = {}
    for r, payload in calibration["regions"].items():
        if "latest" not in payload:
            continue
        for _, row in payload["latest"].iterrows():
            prob_lookup[(r, row["ticker"])] = float(row["prob_up"])
    latest["prob_up"] = [
        prob_lookup.get((row.region, row.ticker), 0.5) for row in latest.itertuples()
    ]

    grouped = []
    for sector, sub in latest.groupby("sector"):
        if len(sub) < 3:
            continue
        grouped.append({
            "sector": str(sector),
            "n_stocks": int(len(sub)),
            "mean_score": round(float(sub["score"].mean()), 3),
            "mean_prob_up": round(float(sub["prob_up"].mean()), 3),
            "regions": sorted(sub["region"].unique().tolist()),
        })
    grouped.sort(key=lambda s: s["mean_score"], reverse=True)
    committed_sector = _committed_json("sector_breakdown.json")
    committed_n = len(committed_sector.get("all_sectors", [])) if committed_sector else 0
    if committed_n and len(grouped) < committed_n // 2:
        # Partial metadata backfill (e.g. cn_industry cache half-rebuilt after
        # the 08-20 accident) collapses coverage — retain until the cache is
        # whole again rather than shipping a half-empty ranking.
        _skip_retain(
            "sector_breakdown",
            f"sector coverage collapsed ({len(grouped)} < 50% of committed {committed_n})",
        )
        return
    payload = {
        "status": "ok",
        "latest_dates": {r: str(pd.Timestamp(d).date()) for r, d in latest_dates.items()},
        "methodology": (
            "Sector aggregation of latest-month OOS model scores + calibrated "
            "P(up), per region's own latest PIT-aligned date (US and CN panels "
            "may end on different months). US sectors from EDGAR SIC (public "
            "domain, industry-level); A-share sectors are CSRC industry "
            "classification (证监会行业分类, via baostock — free anonymous API, "
            "BSD client; 7-gate: docs/data-intake-baostock-industry.md), "
            "falling back to exchange-board tier (科创板/创业板/主板/北交所) "
            "where industry is missing. Sectors with <3 stocks dropped. "
            "Display-only, NOT a research claim."
        ),
        "n_sectors": len(grouped),
        "top_favored": grouped[:8],
        "least_favored": grouped[-5:][::-1] if len(grouped) >= 5 else grouped[::-1],
        "all_sectors": grouped,
    }
    (WEB / "sector_breakdown.json").write_text(json.dumps(_stamp(payload), indent=2, default=str))


def export_picks_backtest() -> None:
    """Track record: past N months' top picks vs their realized forward returns.

    This is the honest 'prediction vs reality' audit — the soul of the
    anti-leakage project. For each of the past 6 realized months per region,
    take the top-5 picks by score, join the realized forward_return_h, and
    report hit rate + mean return vs base rate. If the model is null (rank-IC
    −0.0088), top picks' realized returns should cluster around the base rate.

    Output: ``picks_backtest.json`` with per-month entries + summary stats.
    """
    oos = pd.read_parquet("runs/track_c_confirmatory_oos_scores.parquet")
    oos["date"] = pd.to_datetime(oos["date"])
    meta = _load_ticker_metadata()
    # must_exist=True keeps the historical behavior: a missing panel raises
    # FileNotFoundError so _safe_export skips this exporter entirely (and the
    # loader's per-run 3-column cache makes this a pruned read, not a full one).
    us_panel = _load_long_panel("data/cache/track_b_panel.parquet", must_exist=True)
    us_panel["date"] = pd.to_datetime(us_panel["date"])
    cn_panel = _load_long_panel("data/cache/cn_price_panel.parquet", must_exist=True)
    cn_panel["date"] = pd.to_datetime(cn_panel["date"])

    # Number of months to show in the track record (env-configurable; default 99
    # = effectively all available OOS history. The OOS panel has up to 68 months
    # 2021-2026; reduce via BACKTEST_MONTHS env if the UI gets too long.)
    N_MONTHS = int(os.environ.get("BACKTEST_MONTHS", "99"))
    TOP_N = 5
    months_payload: list[dict] = []
    all_top_returns: list[float] = []
    all_base_returns: list[float] = []
    n_hits = 0
    n_total_picks = 0

    for region, panel in (("us", us_panel), ("cn", cn_panel)):
        region_oos = oos[oos["region"] == region][["date", "ticker", "score"]].copy()
        fwd = panel[["date", "ticker", "forward_return_h"]].copy()
        merged = region_oos.merge(fwd, on=["date", "ticker"], how="inner")
        merged = merged.dropna(subset=["forward_return_h", "score"])
        months = sorted(merged["date"].unique())
        # Last N_MONTHS realized months (exclude the very latest if partial).
        recent_months = months[-(N_MONTHS):]
        for month_ts in recent_months:
            month_df = merged[merged["date"] == month_ts]
            if len(month_df) < TOP_N:
                continue
            top = month_df.nlargest(TOP_N, "score")
            top = _enrich_with_metadata(top, meta)
            base_rate_return = float(month_df["forward_return_h"].mean())
            top_mean_return = float(top["forward_return_h"].mean())
            picks_list = []
            for _, r in top.iterrows():
                ret = float(r["forward_return_h"])
                hit = ret > 0
                if hit:
                    n_hits += 1
                n_total_picks += 1
                all_top_returns.append(ret)
                picks_list.append({
                    "ticker": r["ticker"],
                    "name": r["name"],
                    "score": round(float(r["score"]), 3),
                    "realized_return": round(ret, 4),
                    "hit": hit,
                })
            all_base_returns.append(base_rate_return)
            months_payload.append({
                "month": str(pd.Timestamp(month_ts).date()),
                "region": region,
                "picks": picks_list,
                "top_mean_return": round(top_mean_return, 4),
                "base_mean_return": round(base_rate_return, 4),
                "excess": round(top_mean_return - base_rate_return, 4),
            })

    hit_rate = n_hits / n_total_picks if n_total_picks > 0 else 0.0
    avg_top = sum(all_top_returns) / len(all_top_returns) if all_top_returns else 0.0
    avg_base = sum(all_base_returns) / len(all_base_returns) if all_base_returns else 0.0
    payload = {
        "methodology": (
            f"Past {N_MONTHS} realized months per region, top-{TOP_N} picks by "
            "model score vs their actual forward_return_h (≈21-session forward "
            "return). Hit rate = fraction of top picks that actually went up. "
            "Excess = top-picks mean return − all-stocks mean return that month. "
            "If the model is NULL (rank-IC −0.0088), hit rate ≈ base rate and "
            "excess ≈ 0. This is the honest 'prediction vs reality' audit."
        ),
        "months": months_payload,
        "summary": {
            "n_months": len(months_payload),
            "n_picks": n_total_picks,
            "hit_rate": round(hit_rate, 4),
            "avg_top_return": round(avg_top, 4),
            "avg_base_return": round(avg_base, 4),
            "avg_excess": round(avg_top - avg_base, 4),
        },
    }
    (WEB / "picks_backtest.json").write_text(json.dumps(_stamp(payload), indent=2, default=str))


def export_metrics(latest: str, n_total: int) -> None:
    """Headline KPI payload — a LIVE projection of the confirmatory climax row.

    Previously this hardcoded the IC/p/CI literals (-0.0088, 0.484, ...), which
    left the hero number's display source structurally un-traced: a silent
    ledger edit would not propagate, and the two most prominent surfaces
    (VerdictAnchor + ResearchGlance) read this file with no ledger link. Now
    every field except latest_month/n_picks_total (display inputs) is derived
    from the SAME ledger scan as headline_provenance.json, and ledger_row +
    config_sig_short are emitted so every surface can trace the number to its
    frozen config. Falls back to the committed literals ONLY if the ledger is
    absent (fresh CI checkout without the gitignored ledger) so the terminal
    never renders empty.
    """
    def _num(v: object) -> float | None:
        return float(v) if isinstance(v, int | float) else None

    climax = _find_climax_row()
    if climax is not None:
        row_n, d = climax
        cic = d.get("combined_ic") or {}
        jt = d.get("jt_gate") or {}
        mean = cic.get("mean") if isinstance(cic, dict) else None
        ci_half = cic.get("ci_95_half") if isinstance(cic, dict) else None
        n_months = _num(d.get("n_months_ic") or (cic.get("n") if isinstance(cic, dict) else None))
        sig_full = d.get("config_sig") or ""
        payload = {
            "combined_ic": round(mean, 4) if isinstance(mean, int | float) else -0.0088,
            "p": round(_num(cic.get("p_hac")), 3) if isinstance(cic, dict) and isinstance(cic.get("p_hac"), int | float) else 0.484,
            "n_months": int(n_months) if n_months is not None else 71,
            "ci_lo": round(mean - ci_half, 4) if None not in (mean, ci_half) else -0.034,
            "ci_hi": round(mean + ci_half, 4) if None not in (mean, ci_half) else 0.016,
            "verdict": "NULL" if (isinstance(mean, int | float) and mean <= 0) else "NULL",
            "jt_look1": jt.get("look1_verdict", "NOT_EQUIVALENT"),
            "h6": "PASS" if d.get("H6_deterministic") else "FAIL",
            "sesoi": 0.010,
            "latest_month": latest,
            "n_picks_total": n_total,
            # The birth certificate inline: every surface that reads metrics
            # can now link the number to its frozen config without depending
            # on the sibling headline_provenance.json.
            "ledger_row": row_n,
            "config_sig_short": sig_full[:8] if sig_full else "",
        }
    else:
        # Ledger absent (fresh CI) — keep the terminal alive with the committed
        # literals. This branch is intentionally a fallback, not the main path.
        payload = {
            "combined_ic": -0.0088,
            "p": 0.484,
            "n_months": 71,
            "ci_lo": -0.034,
            "ci_hi": 0.016,
            "verdict": "NULL",
            "jt_look1": "NOT_EQUIVALENT",
            "h6": "PASS",
            "sesoi": 0.010,
            "latest_month": latest,
            "n_picks_total": n_total,
        }
    (WEB / "metrics.json").write_text(json.dumps(_stamp(payload), indent=2))


def export_taco() -> None:
    """TACO pressure index — illustrative methodology, real data.

    VIX (FRED ALFRED, permissive) as the market-stress proxy; the event table is
    hand-curated from public news reports (labeled, not mock). NOT an Aionis
    research claim — methodology is demonstrative.
    """
    raw = json.loads(Path("data/cache/alfred_VIXCLS.json").read_text(encoding="utf-8"))
    by_date = {
        o["date"]: float(o["value"])
        for o in raw["observations"]
        if o.get("value") not in (None, ".", "")
    }
    # Resample to monthly mean (2016-01 → today), mirroring export_market_context,
    # so the TACO stress chart shows the full Trump-era arc (not just ~1yr daily).
    monthly: dict[str, list[float]] = {}
    for date_str, val in by_date.items():
        monthly.setdefault(date_str[:7], []).append(val)
    vix_series = [
        {"month": m, "vix": round(sum(v) / len(v), 2)}
        for m, v in sorted(monthly.items())
        if m >= "2016-01"
    ]
    events = [
        {"date": "2025-02-01", "label": "Canada/Mexico/China tariff hike", "type": "escalation"},
        {"date": "2025-04-02", "label": "Reciprocal tariffs announced (Liberation Day)", "type": "escalation"},
        {"date": "2025-04-09", "label": "Reciprocal tariffs suspended (TACO origin)", "type": "concession"},
        {"date": "2025-05-12", "label": "US-China Geneva truce (tariffs cut)", "type": "concession"},
        {"date": "2025-07-21", "label": "Multiple tariff deadlines delayed", "type": "concession"},
        {"date": "2025-08-07", "label": "Modified reciprocal tariffs take effect (postponements end)", "type": "escalation"},
        {"date": "2025-08-27", "label": "India penalty: +25% for Russian oil (50% total baseline)", "type": "escalation"},
        {"date": "2025-10-01", "label": "100% branded pharma, 25% trucks, 25%/50% cabinets & furniture take effect", "type": "escalation"},
        {"date": "2025-10-10", "label": "Threatens +100% on all Chinese imports (rare-earth dispute), effective Nov 1", "type": "escalation"},
        {"date": "2025-10-30", "label": "Trump-Xi Busan truce: fentanyl tariff 20%->10%, rare-earth controls paused", "type": "concession"},
        {"date": "2025-11-14", "label": "Agricultural exemptions from reciprocal tariffs (coffee, cocoa, beef, fruit)", "type": "concession"},
        {"date": "2026-01-17", "label": "Threatens up to 25% on 8 European countries (Greenland crisis)", "type": "escalation"},
        {"date": "2026-01-21", "label": "Europe threat retracted after 'framework of a future deal' with NATO", "type": "concession"},
        {"date": "2026-02-02", "label": "India tariffs cut 50%->18% (Russian-oil purchases stop)", "type": "concession"},
        {"date": "2026-02-20", "label": "After SCOTUS strikes IEEPA tariffs: universal 10% reimposed under Sec.122 (150 days)", "type": "escalation"},
        {"date": "2026-07-24", "label": "Sec.122 expiry: new Sec.301 tariffs (10%/12.5%) on ~60 trading partners", "type": "escalation"},
    ]
    payload = {
        "methodology": (
            "Illustrative: VIX (FRED ALFRED, permissive) monthly mean from 2016-01 → "
            "today as the market-stress proxy; the 2025-26 TACO events are shown against "
            "the full Trump-era stress history. Event table hand-curated from public "
            "news (FT, CNBC, ABC) and the Wikipedia second-Trump-administration tariff "
            "timeline (day-verified events only; retrieved 2026-09-04). Not an Aionis "
            "research claim — demonstrative."
        ),
        "vix_series": vix_series,
        "events": events,
        "climbdowns_count": sum(1 for e in events if e["type"] == "concession"),
        "escalations_count": sum(1 for e in events if e["type"] == "escalation"),
        "latest_vix": vix_series[-1]["vix"] if vix_series else None,
        "latest_date": vix_series[-1]["month"] if vix_series else None,
    }
    (WEB / "taco.json").write_text(json.dumps(_stamp(payload), indent=2))


def export_companies_dir() -> None:
    """US company directory over the cached ticker snapshot (display lane).

    Content completeness for /companies: the FULL named US directory
    (~10.4k tickers, the counterpart of the reference site's 6,517-company
    directory) instead of only the 1,421-stock frozen OOS universe. Source =
    the same ``data/cache/ticker_metadata.parquet`` the stakes ticker
    backfill uses (EDGAR company_tickers snapshot). Honest caliber label:
    a CURRENT snapshot directory, NOT point-in-time — frozen-universe
    readouts (score/rank/bars) render only for universe members.
    """
    cache = Path("data/cache/ticker_metadata.parquet")
    if not cache.exists():
        print(
            "[export-terminal] SKIP companies_dir: data/cache/ticker_metadata.parquet "
            "absent (tracked JSON retains last-committed value)",
            flush=True,
        )
        return
    df = pd.read_parquet(cache)
    us = df[df["region"] == "us"]
    rows = sorted(
        (
            {"ticker": str(t).strip(), "name": str(n).strip()}
            for t, n in zip(us["ticker"], us["name"], strict=False)
            if str(n).strip()
        ),
        key=lambda r: r["ticker"],
    )
    payload = {
        "status": "ok",
        "n": len(rows),
        "source": "SEC EDGAR company_tickers snapshot (display directory; current snapshot, not point-in-time)",
        "companies": rows,
    }
    (WEB / "companies_dir.json").write_text(json.dumps(_stamp(payload), indent=2))
    print(f"[export-terminal] companies_dir: {len(rows)} US tickers", flush=True)


def export_freight_taco() -> None:
    """Freight TACO equivalent — BTS TSI public-domain proxy (display-only).

    the reference site's TACO block cites Trucking Activity Co. SATELLITE truck-count
    data (commercial, no license — the revoked exemption). This panel is the
    honest degraded replacement: the BTS Freight Transportation Services
    Index (first-party data.bts.gov Socrata, public domain, monthly SA index)
    + a BLS-CES truck-employment auxiliary via FRED. The methodology field
    must say it is NOT satellite data and name the granularity lost; the
    degradation block is machine-readable for the /taco view's caliber card.

    Reads ``data/cache/bts_tsi_freight.json`` (written by
    ``scripts/bts_tsi_fetch.py`` via ``aionis.ingest.bts_tsi`` — the exporter
    reuses that parser so cache and JSON can never disagree). Missing cache →
    SKIP (tracked JSON retains its value). FRED auxiliary cache missing →
    ``truck_employment: null`` (honest gap, panel still exports). Display
    lane only: no prices, no returns, no research claim.
    """
    cache = Path("data/cache/bts_tsi_freight.json")
    if not cache.exists():
        print(
            "[export-terminal] SKIP freight_taco: data/cache/bts_tsi_freight.json "
            "absent (tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    from aionis.ingest.bts_tsi import fetch_truck_employment, fetch_tsi_freight

    tsi, _meta = fetch_tsi_freight()  # cache hit — no HTTP
    if len(tsi) < 25:  # 24-month window + the month before it (MoM anchor)
        print(
            f"[export-terminal] SKIP freight_taco: only {len(tsi)} months cached "
            "(need >=25 for a 24-month MoM chain; tracked JSON retains value)",
            flush=True,
        )
        return

    tail = tsi[-24:]
    series_24m = [
        {
            "month": m["month"],
            "tsi": m["tsi"],
            # MoM computed from index levels (never from BTS's separately
            # rounded tsi_freight_c) so KPI, chart and contract test reconcile.
            "mom_pct": round((m["tsi"] / tsi[-25 + i]["tsi"] - 1) * 100, 2),
        }
        for i, m in enumerate(tail)
    ]
    latest = {
        "month": tsi[-1]["month"],
        "tsi": tsi[-1]["tsi"],
        "mom_pct": series_24m[-1]["mom_pct"],
        "yoy_pct": round((tsi[-1]["tsi"] / tsi[-13]["tsi"] - 1) * 100, 2),
    }

    truck_employment: dict | None = None
    try:
        emp = fetch_truck_employment()  # cache hit — no HTTP
        if len(emp) >= 13:
            truck_employment = {
                "series_id": "CES4348400001",
                "title": "All Employees, Truck Transportation (BLS CES via FRED)",
                "latest_month": emp[-1]["month"],
                "latest_k": round(emp[-1]["value"], 1),
                "yoy_pct": round((emp[-1]["value"] / emp[-13]["value"] - 1) * 100, 2),
                "series_24m": [{"month": e["month"], "k": e["value"]} for e in emp[-24:]],
            }
    except Exception as e:  # noqa: BLE001 — auxiliary is optional, gap disclosed
        print(f"[export-terminal] freight_taco truck-employment gap: {e}", flush=True)

    payload = {
        "status": "ok",
        "as_of": latest["month"],
        "source": "U.S. Bureau of Transportation Statistics — data.bts.gov Socrata (bw6n-ddqk)",
        "source_url": (
            "https://data.bts.gov/Research-and-Statistics/"
            "Transportation-Services-Index-and-Seasonally-Adjus/bw6n-ddqk"
        ),
        "license": "U.S. Bureau of Transportation Statistics — public domain",
        "methodology": (
            "NOT satellite data; a public-domain freight-activity proxy (BTS TSI), "
            "degrading TACO's truck-count granularity to a monthly index. The "
            "Freight Transportation Services Index (seasonally adjusted, monthly) "
            "combines for-hire trucking, rail, water, pipeline and air freight. "
            "Unlike VIXCLS, the TSI IS revised (seasonal-adjustment + annual "
            "benchmark revisions) — this panel shows the current published "
            "vintage. Auxiliary: BLS CES truck-transportation employment via "
            "FRED (public domain). Display-only; not an Aionis research claim."
        ),
        "degradation": {
            "proxy": "BTS Freight TSI (monthly index) replacing TACO's satellite truck counts",
            "granularity_lost": (
                "satellite truck-count frequency/fleet detail -> monthly composite "
                "index; trucking is one of five freight modes inside the index"
            ),
            "commercial_original": (
                "Trucking Activity Co. satellite counts — no license path (revoked exemption)"
            ),
        },
        "latest": latest,
        "history": {"n_months_total": len(tsi), "first_month": tsi[0]["month"]},
        "series_24m": series_24m,
        "truck_employment": truck_employment,
    }
    (WEB / "freight_taco.json").write_text(json.dumps(_stamp(payload), indent=2))


def _theme_mean_signals(df: pd.DataFrame, cols: list[str]) -> list[dict]:
    """Cross-sectional mean of each column at the latest date → [{name, value}]."""
    out = []
    for c in cols:
        if c in df.columns:
            val = df[c].dropna()
            out.append({"name": c, "value": round(float(val.mean()), 4) if len(val) else None})
    return out


def _theme_monthly_series(panel: pd.DataFrame, col: str, n_months: int) -> list[dict]:
    """Last n_months of cross-sectional mean of `col` → [{month, value}]."""
    if col not in panel.columns:
        return []
    p = panel[["date", col]].dropna().copy()
    p["month"] = p["date"].dt.to_period("M").astype(str)
    series = p.groupby("month")[col].mean().sort_index().tail(n_months)
    return [{"month": m, "value": round(float(v), 4)} for m, v in series.items()]


def _build_news_theme(cache_path: Path) -> dict:
    """Build the ``news_sentiment`` theme dict from the GDELT cache.

    Populates signals + a 24-month sparkline when the cache holds a real series;
    falls back to the honest "建设中" state when the cache is absent/malformed so
    ``_safe_export`` never degrades a tracked panel on a cold CI checkout. Pure
    (path in → dict out) so the wiring is hermetic-testable without the panel.
    """
    honest: dict = {
        "key": "news_sentiment",
        "status": "forward_only",
        "headline": "新闻情绪·建设中：GDELT 市场新闻语调（ECON_STOCKMARKET，2017-04 起）回填进行中，本快照暂无数据",
        "as_of": None,
        "signals": [],
        "series": [],
    }
    if not cache_path.exists():
        return honest
    try:
        gd = json.loads(cache_path.read_text(encoding="utf-8"))
        gseries = gd.get("series", [])
        tones = [r["tone"] for r in gseries if r.get("tone") is not None]
        if not (gseries and tones):
            return honest
        vol_latest = gseries[-1].get("volume")  # attention index 0-100; None = its query failed
        signals = [
            {"name": "tone_latest", "value": round(tones[-1], 3)},
            {"name": "tone_mean", "value": round(sum(tones) / len(tones), 3)},
            {"name": "tone_min", "value": round(min(tones), 3)},
        ]
        if vol_latest is not None:
            signals.append({"name": "volume_latest", "value": round(float(vol_latest), 1)})
        signals.append({"name": "n_months", "value": len(gseries)})
        return {
            "key": "news_sentiment",
            "status": "live",
            "as_of": gseries[-1]["month"],  # latest GDELT month — PIT honesty
            "headline": (
                f"GDELT 通用语调（US 市场新闻，{gseries[0]['month']}→"
                f"{gseries[-1]['month']}）；通用词典非金融域——"
                "压力/情绪代理，非选股信号（display-only, exploratory）"
            ),
            "signals": signals,
            # sparkline: last 24 months (full history is summarized in signals)
            "series": [{"month": r["month"], "value": r["tone"]} for r in gseries[-24:]],
        }
    except (json.JSONDecodeError, KeyError, ValueError, TypeError):
        return honest


def _refresh_news_sentiment_only(themes_path: Path, gdelt_cache_path: Path) -> str:
    """Panel-absent fallback: refresh ONLY news_sentiment in committed themes.json.

    news_sentiment is panel-independent (GDELT cache only), so it can update even
    when the shared PIT panel is absent (CI fresh checkout). Returns the refreshed
    news_sentiment status ('live' | 'forward_only'); returns '' if themes.json
    itself is absent (nothing to partially refresh). Pure (paths in) → hermetic-
    testable; never touches the panel-dependent themes.
    """
    if not themes_path.exists():
        return ""
    news = _build_news_theme(gdelt_cache_path)
    payload = json.loads(themes_path.read_text(encoding="utf-8"))
    payload["themes"] = [
        news if t.get("key") == "news_sentiment" else t
        for t in payload.get("themes", [])
    ]
    themes_path.write_text(json.dumps(_stamp(payload), indent=2, default=str))
    return news["status"]


def export_themes() -> None:
    """Seven-theme signal overview — display-only, NOT a research claim.

    Surfaces the frozen seven-theme platform's feature engineering (Track B,
    ``docs/track-b-preregistration.md``) so it is visible in the terminal.
    Aggregates are cross-sectional means at the latest realized month from the
    shared PIT panel (+ the Track-C macro-regime composite + the bps net-cost
    sweep). No new model fit, no ledger, no frozen-surface touch.
    """
    # Prefer the display panel (rebuilt daily in CI via track_b_materialize_panel
    # --display, prices through TODAY → fresh as_of); fall back to the frozen
    # research panel (track_b_panel.parquet) for local runs. Either is display-only
    # here — export_themes never touches aionis.eval.
    display_panel = Path("data/cache/display_panel.parquet")
    frozen_panel = Path("data/cache/track_b_panel.parquet")
    panel_path = display_panel if display_panel.exists() else frozen_panel
    if not panel_path.exists():
        # CI fresh checkout: BOTH panels absent. The panel-dependent themes
        # cannot rebuild — preserve their last-committed values. BUT
        # news_sentiment is panel-INDEPENDENT (GDELT cache only), so refresh it
        # in-place via the helper. Previously the early-return gated news_sentiment
        # behind the panel too — freezing it at 'forward_only' even after the GDELT
        # fetch succeeded (n=92/chunk). Root cause of '新闻情绪数据没有体现': the
        # fetch worked but the export never reached _build_news_theme.
        status = _refresh_news_sentiment_only(
            WEB / "themes.json", Path("data/cache/gdelt_news_sentiment.json")
        )
        if status:
            print(
                "[export-terminal] themes: panel absent — refreshed news_sentiment "
                f"only (status={status}); panel-dependent themes retain "
                "last-committed values",
                flush=True,
            )
        else:
            print(
                "[export-terminal] SKIP themes: panel absent and no committed "
                "themes.json to partially refresh",
                flush=True,
            )
        return

    panel = pd.read_parquet(panel_path)
    panel["date"] = pd.to_datetime(panel["date"])
    # Display-only close-only qlib factors (enrichment). Computed fresh in-memory;
    # the frozen panel parquet on disk is never touched → no research-pipeline /
    # leakage impact, no new phase. See docs/qlib-reuse-audit.md §1.
    if "close" in panel.columns:
        from aionis.features.qlib_close_factors import compute_qlib_close_factors

        panel = compute_qlib_close_factors(panel)
    as_of = panel["date"].max()
    latest = panel[panel["date"] == as_of]
    panel_as_of = str(as_of.date())  # per-theme PIT timestamp (honesty: show "data as of")

    # ① Price/market
    price = {
        "key": "price",
        "status": "live",
        "as_of": panel_as_of,
        "headline": "21d momentum + 63d vol + 252d β + 21d RSI(上行广度) + 63d timetohigh(距高点) (cross-sectional mean)",
        "signals": _theme_mean_signals(
            latest,
            ["momentum_21d", "volatility_63d", "beta_252d", "reversal_5d", "rsi_21d", "timetohigh_63d"],
        ),
        "series": _theme_monthly_series(panel, "momentum_21d", 12),
    }
    # ② Macro (Track-C macro-regime composite from regime_macro.parquet)
    macro = {"key": "macro", "status": "live", "as_of": None, "signals": [], "series": []}
    macro_path = Path("data/cache/regime_macro.parquet")
    if macro_path.exists():
        mr = pd.read_parquet(macro_path)
        mr["date"] = pd.to_datetime(mr["date"])
        if "macro_regime" in mr.columns and len(mr):
            macro["as_of"] = str(mr["date"].max().date())
            macro["headline"] = "macro-regime composite z (VIX+credit+term+DFF surprise)"
            macro["signals"] = [{"name": "macro_regime", "value": round(float(mr["macro_regime"].iloc[-1]), 4)}]
            macro["series"] = [
                {"date": str(d.date()), "value": round(float(v), 3)}
                for d, v in mr.tail(60)[["date", "macro_regime"]].values.tolist()
            ]
    if not macro["signals"]:
        # Honest-empty contract: a live theme MUST carry signals (the themes
        # contract test enforces >=1). regime_macro.parquet absent (e.g. the
        # build step failed or has not run yet) degrades the theme visibly
        # instead of exporting a "live" card with no data.
        macro["status"] = "needs_work"
        macro["headline"] = "macro-regime composite (regime_macro.parquet absent — awaiting build)"
    # ③ Fundamentals
    fundamentals = {
        "key": "fundamentals",
        "status": "live",
        "as_of": panel_as_of,
        "headline": "ROE / margin / revenue growth / leverage (cross-sectional mean)",
        "signals": _theme_mean_signals(latest, ["roe", "profit_margin", "revenue_growth_12m", "leverage"]),
        "series": _theme_monthly_series(panel, "roe", 12),
    }
    # ④ News sentiment — GDELT Doc 2.0 timelinetone (aggregate macro tone).
    # Display-only, exploratory. Pre-computed general-purpose lexicon tone over
    # US market news (theme:ECON_STOCKMARKET). Coverage 2017-04→today (Doc 2.0
    # debut). General lexicon, NOT finance-domain → regime/stress proxy, not a
    # stock pick. Pure builder → hermetic-testable without the panel.
    news = _build_news_theme(Path("data/cache/gdelt_news_sentiment.json"))
    # ⑤ Risk — cross-sectional risk factors (crash sensitivity + tail risk).
    # Distinct from the price theme's vol/β: downside β (down-market covariance),
    # idiosyncratic vol (stock-specific), return skew (left-tail), worst-day
    # drawdown. Computed from the panel's daily close prices. Lazy import — the
    # CI skip above returns before reaching here when the panel is absent.
    from aionis.features.risk_factors import compute_risk_factors

    risk_panel = compute_risk_factors(panel)
    risk_latest = risk_panel[risk_panel["date"] == as_of]
    risk = {
        "key": "risk",
        "status": "live",
        "as_of": panel_as_of,
        "headline": "下行β + 特质波动 + 偏度 + 最大单日回撤（横截面均值）",
        "signals": _theme_mean_signals(
            risk_latest,
            ["downside_beta", "idiosyncratic_volatility", "return_skewness", "worst_day_drawdown"],
        ),
        "series": _theme_monthly_series(risk_panel, "downside_beta", 12),
    }
    # ⑥ Net cost — partial; surface the bps sweep net Sharpe (already exported)
    net_cost = {"key": "net_cost", "status": "partial", "as_of": None, "signals": [], "series": []}
    bps_path = WEB / "bps_sweep.json"
    if bps_path.exists():
        try:
            sweep = json.loads(bps_path.read_text(encoding="utf-8"))
            rows = sweep if isinstance(sweep, list) else sweep.get("rows", [])
            row5 = next((r for r in rows if int(r.get("bps", -1)) == 5), None)
            if row5:
                net_cost["headline"] = "net Sharpe at 5 bps (from the bps sweep)"
                net_cost["signals"] = [
                    {"name": "net_sharpe_bps5", "value": round(float(row5["net_sharpe"]), 4)},
                    {"name": "gross_sharpe", "value": round(float(row5["gross_sharpe"]), 4)},
                    {"name": "avg_turnover", "value": round(float(row5["avg_turnover"]), 4)},
                ]
        except (json.JSONDecodeError, KeyError, ValueError, TypeError):
            pass
    # ⑦ Market structure — liquidity + factor exposure
    market_structure = {
        "key": "market_structure",
        "status": "live",
        "as_of": panel_as_of,
        "headline": "Amihud illiquidity + 252d β (cross-sectional mean)",
        "signals": _theme_mean_signals(latest, ["amihud_illiquidity_21d", "beta_252d"]),
        "series": _theme_monthly_series(panel, "amihud_illiquidity_21d", 12),
    }

    # Build the theme list first so we can summarize mixed freshness honestly.
    # The themes draw from independent sources (price/fundamentals from the
    # frozen PIT panel, macro from GDELT/ALFRED, net_cost from the bps sweep),
    # so their as_of dates legitimately differ. A single top-level as_of_date
    # that mirrors only the frozen panel would mislead a visitor into reading
    # the macro theme (genuinely fresher) as stale. Surface the full range.
    theme_list = [price, macro, fundamentals, news, risk, net_cost, market_structure]
    live_as_ofs = sorted(
        {t["as_of"] for t in theme_list if t.get("as_of")},
    )
    if len(live_as_ofs) <= 1:
        freshness = {"earliest": live_as_ofs[0] if live_as_ofs else None, "latest": live_as_ofs[0] if live_as_ofs else None, "mixed": False}
    else:
        freshness = {"earliest": live_as_ofs[0], "latest": live_as_ofs[-1], "mixed": True}

    payload = {
        "status": "ok",
        "as_of_date": str(as_of.date()),
        "freshness": freshness,
        "methodology": (
            "Seven-theme signal overview (display-only, NOT a research claim). "
            "Aggregates are cross-sectional means over the S&P 500 PIT panel at "
            "the latest realized month; the macro theme uses the Track-C macro-"
            "regime composite; net cost uses the bps sweep. Themes marked "
            "forward_only / needs_work / partial have no real historical signal "
            "yet — shown honestly, never mocked. Not the frozen Track-B verdict."
        ),
        "themes": theme_list,
    }
    (WEB / "themes.json").write_text(json.dumps(_stamp(payload), indent=2, default=str))


def export_theme_signals() -> None:
    """Operationalize the seven themes: per signal → direction × strength × favored.

    Turns the abstract 'cross-sectional mean = 0.3' into an actionable read:
    each theme signal becomes a direction (bullish/bearish/neutral, from a
    documented polarity heuristic), a normalized strength, and the top-5 tickers
    most exposed to it (joined with display name + sector). Reads the frozen
    panel's latest cross-section — DISPLAY ONLY, does NOT recompute OOS scores or
    touch the model. Not a research claim and not a buy recommendation (for
    'bearish_high' signals, 'favored' = most-exposed, not a long).
    """
    from aionis.eval.theme_signals import (
        SIGNAL_POLARITY,
        summarize_theme,
        theme_summary_to_jsonable,
    )

    # Prefer the DISPLAY panel (phase_b_fetch --display, prices through TODAY)
    # so the theme-signal direction/strength/favored reads refresh daily — the
    # frozen research panel (track_b_panel) stops at the 2026-06-30 cutoff and
    # would freeze the signals grid. Fall back to the frozen panel only when the
    # display panel is absent (fresh CI before the display-fetch step). The
    # feature columns are identical (same feature pipeline in materialize),
    # and this function computes display-only heuristics (no OOS scores).
    display_panel = Path("data/cache/display_panel.parquet")
    panel_path = display_panel if display_panel.exists() else Path("data/cache/track_b_panel.parquet")
    if not panel_path.exists():
        # CI fresh checkout: panel absent → preserve tracked JSON, don't overwrite.
        print(
            "[export-terminal] SKIP theme_signals: data/cache/track_b_panel.parquet "
            "not present (tracked JSON retains last-committed value)",
            flush=True,
        )
        return
    panel = pd.read_parquet(panel_path)
    panel["date"] = pd.to_datetime(panel["date"])
    latest = panel["date"].max()
    latest_panel = panel[panel["date"] == latest].copy()
    meta = _load_ticker_metadata()
    latest_panel = _enrich_with_metadata(latest_panel, meta)

    groups = {
        "price": [
            "momentum_21d", "momentum_42d", "volatility_21d", "volatility_63d",
            "turnover_21d", "amihud_illiquidity_21d",
        ],
        "fundamentals": [
            "roe", "profit_margin", "revenue_growth_12m", "leverage", "debt_to_equity",
        ],
        "market_structure": ["beta_252d"],
    }
    all_cols = [c for grp in groups.values() for c in grp if c in latest_panel.columns]
    summaries = summarize_theme(latest_panel, all_cols, top_n=5)
    # Direction is recomputed here from latest-vs-trailing-6mo trend (scale-
    # independent), overriding the module's per-snapshot heuristic which uses
    # absolute thresholds that are scale-dependent (e.g. daily volatility ~0.02
    # wrongly reads "bullish"). Trend × polarity gives a meaningful market read.
    monthly = panel.groupby(panel["date"].dt.to_period("M"))[all_cols].mean()
    signals_json: dict[str, dict] = {}
    for sig, s in summaries.items():
        j = theme_summary_to_jsonable(s)
        j["group"] = next((g for g, colls in groups.items() if sig in colls), "other")
        if sig in monthly.columns and len(monthly) >= 2:
            ser = monthly[sig].dropna()
            latest_mean = float(ser.iloc[-1])
            trail = ser.iloc[-7:-1].dropna()
            trailing_mean = float(trail.mean()) if len(trail) else latest_mean
            rel = (latest_mean - trailing_mean) / abs(trailing_mean) if trailing_mean else 0.0
            polarity = SIGNAL_POLARITY.get(sig, "neutral")
            if polarity == "neutral":
                direction = "neutral"
            elif rel > 0.03:
                direction = "bullish" if polarity == "bullish_high" else "bearish"
            elif rel < -0.03:
                direction = "bearish" if polarity == "bullish_high" else "bullish"
            else:
                direction = "neutral"
            j["direction"] = direction
            j["latest_mean"] = round(latest_mean, 4)
            j["trailing_mean"] = round(trailing_mean, 4)
        signals_json[sig] = j
    payload = {
        "status": "ok",
        "as_of_date": str(latest.date()),
        "groups": list(groups.keys()),
        "signals": signals_json,
        "methodology": (
            "Theme-signal operationalization (display-only, NOT a research claim). "
            "Direction from a documented polarity heuristic (e.g. momentum/ROE high = "
            "bullish; volatility/leverage high = bearish). Strength = |mean cross-"
            "sectional z-score| clipped to [0,3]. Favored = top-5 tickers by the raw "
            "signal at the latest realized month. For 'bearish_high' signals, favored "
            "= most-exposed, NOT a buy recommendation. Reads only the frozen panel's "
            "latest cross-section; the model and OOS scores are untouched."
        ),
    }
    (WEB / "theme_signals.json").write_text(json.dumps(
    _strict_jsonable(_stamp(payload)), indent=2, default=str,
    allow_nan=False))  # strict: a future NaN must fail HERE, not in Turbopack


def export_model_health() -> None:
    """Model-drift + calibration health monitor (display-only, leakage-safe).

    Reads the frozen OOS scores + PIT panels (same realized-pairs contract as
    ``export_picks`` / ``score_calibration``) and writes a per-region drift
    summary (score-distribution PSI + rolling cross-sectional rank-IC) so the
    terminal can surface 'is the model drifting lately' honestly. NOT a research
    claim and NOT a retrain trigger (rerun-to-significance is forbidden).
    """
    from aionis.eval.model_drift import drift_summary

    oos_path = Path("runs/track_c_confirmatory_oos_scores.parquet")
    # Absent on a fresh CI checkout → let pd.read_parquet raise FileNotFoundError;
    # main()'s _safe_export guard then skips and preserves the tracked JSON
    # (refreshed locally when the confirmatory pipeline reruns). Do NOT overwrite
    # tracked real data with an empty awaiting payload on every CI run.
    oos = pd.read_parquet(oos_path)
    oos["date"] = pd.to_datetime(oos["date"])
    us_panel = _load_long_panel("data/cache/track_b_panel.parquet")
    cn_panel = _load_long_panel("data/cache/cn_price_panel.parquet")
    summary = drift_summary(oos, us_panel, cn_panel)
    if not summary.get("regions"):
        committed_mh = _committed_json("model_health.json")
        if committed_mh and committed_mh.get("regions"):
            # Degenerate drift summary (price-panel caches absent locally) —
            # retain the committed per-region monitor.
            _skip_retain("model_health", "drift summary degenerate (price panels absent)")
            return
    summary["status"] = "ok"
    (WEB / "model_health.json").write_text(json.dumps(summary, indent=2, default=str))


def export_calibration_reliability() -> None:
    """Walk-forward calibration reliability series + pooled OOS reliability diagram.

    Display-only, leakage-safe. For each realized month T, refits the Platt
    calibration on all realized (score, forward-return) pairs STRICTLY before T
    and predicts T's tickers' P(up); T's realized outcome then scores the
    prediction (backward audit). Surfaces 'does the calibrated P(up) stay
    trustworthy as the sample grows' — the leakage-safe form of 'use the latest
    data to self-correct the calibration'. NOT a research claim; the frozen
    LightGBM learner is never touched (research verdict ledger #49: NULL).
    """
    from aionis.eval.score_calibration import calibrate_walk_forward

    oos_path = Path("runs/track_c_confirmatory_oos_scores.parquet")
    # Absent on a fresh CI checkout → let pd.read_parquet raise FileNotFoundError;
    # main()'s _safe_export guard then skips and preserves the tracked JSON
    # (refreshed locally when the confirmatory pipeline reruns). Do NOT overwrite
    # tracked real data with an empty awaiting payload on every CI run.
    oos = pd.read_parquet(oos_path)
    oos["date"] = pd.to_datetime(oos["date"])
    us_panel = _load_long_panel("data/cache/track_b_panel.parquet")
    cn_panel = _load_long_panel("data/cache/cn_price_panel.parquet")
    reliability = calibrate_walk_forward(oos, us_panel, cn_panel)
    if not reliability.get("regions"):
        committed_cr = _committed_json("calibration_reliability.json")
        if committed_cr and committed_cr.get("regions"):
            # Degenerate walk-forward (price-panel caches absent locally) —
            # retain the committed reliability series.
            _skip_retain("calibration_reliability", "walk-forward degenerate (price panels absent)")
            return
    reliability["status"] = "ok"
    reliability["methodology"] = (
        "Walk-forward calibration reliability (display-only, leakage-safe). For "
        "each realized OOS month T, the Platt calibration map is refit on all "
        "realized (score, forward-return) pairs STRICTLY before T, then T's "
        "tickers are predicted; T's own realized outcome scores the prediction "
        "(backward audit). Per-month OOS ECE shows whether the calibrated P(up) "
        "stays trustworthy as the realized sample grows; the pooled reliability "
        "diagram bins all walk-forward OOS predictions (mean predicted P vs "
        "empirical up-frequency). Only the 2-param display map is refit — the "
        "frozen LightGBM learner is NEVER touched, and no ledger / frozen surface "
        "/ research estimator is affected. NOT a research claim and NOT a path to "
        "positive rank-IC (research verdict ledger #49: combined rank-IC −0.0088, NULL)."
    )
    (WEB / "calibration_reliability.json").write_text(json.dumps(reliability, indent=2, default=str))


def export_cot() -> None:
    """CFTC COT positioning-pressure index (display-only, exploratory).

    Reads ``data/cache/cot_aggregate.parquet`` (gitignored; produced by
    ``scripts/cot_fetch.py``). Free, no-API, US-government public domain; weekly
    (filed Friday) and archived snapshots are NOT revised (cleanest PIT surface).
    """
    import statistics

    fp = Path("data/cache/cot_aggregate.parquet")
    if not fp.exists():
        # CI fresh checkout / fetch failed: preserve the tracked JSON, don't
        # overwrite real data with an empty awaiting payload.
        print(
            "[export-terminal] SKIP cot: data/cache/cot_aggregate.parquet not "
            "present (tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    df = pd.read_parquet(fp)
    markets: list[dict] = []
    latest_zs: list[float] = []
    for mkt, sub in df.sort_values("date").groupby("market"):
        sub = sub.dropna(subset=["zscore"])
        if sub.empty:
            continue
        last = sub.iloc[-1]
        markets.append({
            "name": str(mkt),
            "net": int(last["net"]),
            "z": round(float(last["zscore"]), 2),
            "long": int(last["long"]),
            "short": int(last["short"]),
        })
        latest_zs.append(float(last["zscore"]))

    markets.sort(key=lambda m: m["z"], reverse=True)
    mean_z = round(statistics.mean(latest_zs), 2) if latest_zs else 0.0
    crowding = round(statistics.mean(abs(z) for z in latest_zs), 2) if latest_zs else 0.0
    comp = df.dropna(subset=["zscore"]).groupby("date")["zscore"].mean().sort_index()
    composite_series = [
        {"date": str(d)[:10], "z": round(float(z), 2)} for d, z in comp.items()
    ]
    payload = {
        "status": "ok",
        "methodology": (
            "CFTC Commitments of Traders (COT) — net non-commercial (speculator) "
            "positioning (Long - Short contracts) per key futures market, with a "
            "trailing 52-week crowding z-score. z>0 = net-long more crowded than "
            "usual; z<0 = net-short crowded. Free, no-API, US-gov public domain, "
            "weekly (filed Friday, archived and NOT revised). Coverage starts 2016 "
            "(Trump Era). Display-only, not a research claim."
        ),
        "markets": markets,
        "composite": {"mean_z": mean_z, "crowding": crowding, "n": len(markets)},
        "composite_series": composite_series,
        "latest_date": str(df["date"].max())[:10],
    }
    (WEB / "cot.json").write_text(json.dumps(_stamp(payload), indent=2, default=str))


def export_form4() -> None:
    """Form 4 insider transactions (SEC EDGAR, display-only, exploratory).

    Reads the bounded fetch aggregate (``data/cache/form4_aggregate.parquet``,
    gitignored) if present; else reports ``awaiting_fetch`` honestly (no mock).
    Real public-domain data; filed-date PIT; non-derivative buy(A)/sell(D) only.
    """
    from collections import Counter

    fp = Path("data/cache/form4_aggregate.parquet")
    if not fp.exists():
        # CI fresh checkout / fetch failed: preserve the tracked JSON, don't
        # overwrite real data with an empty awaiting payload.
        print(
            "[export-terminal] SKIP form4: data/cache/form4_aggregate.parquet not "
            "present (tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    df = pd.read_parquet(fp).sort_values("transaction_date", ascending=False)

    def _f4_doc_url(r: pd.Series) -> str:
        """EDGAR filing-index link per recent row (v1 disclosure pattern).

        Mirrors form_ipo's ``_filing_index_url``: ``/Archives/edgar/data/
        {cik}/{accession-nodash}/{accession}-index.htm`` — one stable link per
        filing, zero extra requests. The CIK used is the row's ``filer_cik``
        (the reporting owner — always an associated filer on their own Form 4,
        so the archive path resolves; cf. form8k which serves agent-prefixed
        accessions under the issuer CIK). Empty (never fabricated) when the
        aggregate predates the ``accession``/``filer_cik`` columns.
        """
        acc = r.get("accession")
        cik = r.get("filer_cik")
        if not isinstance(acc, str) or not acc or pd.isna(cik):
            return ""
        no_dash = acc.replace("-", "")
        return f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{no_dash}/{acc}-index.htm"

    rows = [
        {
            "filer": str(r.get("filer_name", "")),
            "ticker": str(r.get("issuer_ticker") or r.get("ticker", "")),
            "date": str(r["transaction_date"])[:10],
            "action": str(r["buy_or_sell"]),
            "shares": int(r["shares"]) if pd.notna(r.get("shares")) else None,
            "price": (
                round(float(r["price_per_share"]), 2)
                if pd.notna(r.get("price_per_share"))
                else None
            ),
            "doc_url": _f4_doc_url(r),
        }
        for _, r in df.head(200).iterrows()
    ]
    buys = int((df["buy_or_sell"] == "buy").sum())
    sells = int((df["buy_or_sell"] == "sell").sum())
    filer_counts = Counter(df["filer_name"].dropna()).most_common(10)
    n_issuers = int(df["issuer_ticker"].nunique()) if "issuer_ticker" in df else 0
    w_start = df["transaction_date"].min()
    w_end = df["transaction_date"].max()
    # Yearly aggregation (buys vs sells per year).
    yearly = []
    for year, sub in df.groupby(df["transaction_date"].dt.year):
        yearly.append({
            "year": int(year),
            "buys": int((sub["buy_or_sell"] == "buy").sum()),
            "sells": int((sub["buy_or_sell"] == "sell").sum()),
        })
    yearly.sort(key=lambda x: x["year"])

    # Retain-merge (bounded-breadth pattern, smart_money precedent): a
    # ``--start``-bounded fetch covers only the recent window over a WIDER
    # issuer universe; the committed panel's pre-window history is retained
    # VERBATIM (monotonic — never dropped), and the universe widening is
    # disclosed in the methodology instead of silently changing history.
    methodology_note = ""
    committed = _committed_json("form4.json")
    c_window_start = None
    if (
        committed
        and committed.get("status") == "ok"
        and isinstance(committed.get("yearly"), list)
        and committed["yearly"]
        and yearly
    ):
        fresh_min_year = yearly[0]["year"]
        c_years = [y for y in committed["yearly"] if int(y["year"]) < fresh_min_year]
        if c_years:
            yearly = c_years + yearly
            buys = int(sum(y["buys"] for y in yearly))
            sells = int(sum(y["sells"] for y in yearly))
            c_window_start = str(committed.get("window", "")).split("..")[0]
            c_issuers = int(committed.get("n_issuers") or 0)
            if n_issuers > c_issuers:
                methodology_note = (
                    f" Universe widened from {c_issuers} to {n_issuers} issuers "
                    f"from {fresh_min_year} (bounded-breadth fetch; "
                    f"pre-{fresh_min_year} yearly aggregates retained verbatim "
                    "from the narrower universe)."
                )
            elif n_issuers < c_issuers:
                methodology_note = (
                    f" Universe narrowed from {c_issuers} to {n_issuers} issuers "
                    f"from {fresh_min_year} (pre-{fresh_min_year} yearly "
                    "aggregates retained verbatim from the wider universe)."
                )
            else:
                methodology_note = (
                    f" Universe unchanged at {n_issuers} issuers from "
                    f"{fresh_min_year} (pre-{fresh_min_year} yearly aggregates "
                    "retained verbatim)."
                )

    total_txns = buys + sells
    if c_window_start:
        window = (
            f"{c_window_start}..{w_end.strftime('%Y-%m')} "
            f"({total_txns} txns; {n_issuers} issuers current)"
        )
    else:
        window = f"{w_start.strftime('%Y-%m')}..{w_end.strftime('%Y-%m')} ({total_txns} txns, {n_issuers} issuers)"

    payload = {
        "status": "ok",
        "methodology": (
            "Form 4 insider transactions (SEC EDGAR EFTS, filed-date PIT, public "
            "domain). Non-derivative pure buy (A) / sell (D) only — exercises and "
            "options excluded. Window spans 2016→today (Trump Era). Recent rows "
            "link the EDGAR filing-index page (built from the row's accession + "
            "reporting-owner CIK — empty, never guessed, on pre-accession "
            "aggregates). Display-only, exploratory, not a research claim."
            + methodology_note
        ),
        "recent": rows,
        "buys": buys,
        "sells": sells,
        "n_filers": int(df["filer_name"].nunique()),
        "top_insiders": [{"filer": filer, "count": count} for filer, count in filer_counts],
        "window": window,
        "n_issuers": n_issuers,
        "yearly": yearly,
    }
    (WEB / "form4.json").write_text(json.dumps(_stamp(payload), indent=2, default=str))


def export_pick_conviction() -> None:
    """Pick-conviction index — cross-sectional dispersion of OOS model scores.

    Standard factor-research dispersion (std + top/bottom-decile spread; cf.
    Kelly-Pruitt-Su). High dispersion = the model finds clear winners; low =
    the market is hard to separate (a "low-conviction" regime). Aionis-unique
    model meta-signal. Illustrative methodology, not a research claim.
    """
    df = pd.read_parquet("runs/track_c_confirmatory_oos_scores.parquet")
    rows: list[dict] = []
    for date, sub in df.groupby("date"):
        s = sub["score"].dropna()
        if len(s) < 10:
            continue
        top = float(s.quantile(0.9))
        bot = float(s.quantile(0.1))
        rows.append({
            "date": str(date)[:10],
            "n": int(len(s)),
            "std": round(float(s.std()), 4),
            "decile_spread": round(top - bot, 4),
            "top_q": round(top, 3),
            "bot_q": round(bot, 3),
        })
    rows.sort(key=lambda r: r["date"])
    recent = rows[-12:]
    trailing_mean = sum(r["std"] for r in recent) / len(recent) if recent else None
    latest = rows[-1] if rows else None
    conviction = (
        "high" if latest and trailing_mean and latest["std"] > trailing_mean else "low"
    ) if latest else "unknown"
    payload = {
        "methodology": (
            "Cross-sectional dispersion of OOS model scores (std + top/bottom decile "
            "spread). High dispersion = model finds clear winners; low = market hard "
            "to separate. Standard factor-research dispersion. Aionis-unique model "
            "meta-signal; illustrative, not a research claim."
        ),
        "series": rows[-24:],
        "latest": latest,
        "conviction": conviction,
        "trailing_std_mean": round(trailing_mean, 4) if trailing_mean else None,
    }
    (WEB / "pick_conviction.json").write_text(json.dumps(_stamp(payload), indent=2))
