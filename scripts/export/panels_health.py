"""Data health / API catalog panels (2026-12-09 monolith split, move-only).

G-cluster remainder (design 2.1): data_health (freshness/provenance map of
every committed panel) + api_catalog (per-API license/source matrix).
_DH_FROZEN/_DH_DAILY/_DH_CADENCE, _DATA_HEALTH_MANIFEST, the _dh_* family,
_source_health and _API_LICENSE live here; _dh_read itself was sinked to
export.common (23 cross-cluster call sites). Panels import the shared
kernel from export.common.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from export.common import WEB, _dh_read, _stamp

# --- data health (freshness/provenance map of every panel) --------------------
#
# Structural answer to "why doesn't panel X update": every committed panel is
# classified into exactly one freshness class, and its as_of is read from the
# panel's OWN timestamp fields at export time (never fabricated). Display-only.

_DH_FROZEN = "frozen"  # derived from frozen OOS artifacts (ledger #49 lineage)
_DH_DAILY = "daily"  # recomputed by the daily CI lane from live caches
_DH_CADENCE = "cadence"  # advances on the source's publication rhythm

# (key, json file, category) — as_of extracted per key by _dh_as_of below.
_DATA_HEALTH_MANIFEST: list[tuple[str, str, str]] = [
    ("metrics", "metrics.json", _DH_FROZEN),
    ("picks", "picks.json", _DH_FROZEN),
    ("shorts", "shorts.json", _DH_FROZEN),
    ("picks_meta", "picks_meta.json", _DH_FROZEN),
    ("sector_breakdown", "sector_breakdown.json", _DH_FROZEN),
    ("picks_backtest", "picks_backtest.json", _DH_FROZEN),
    ("ic_monthly", "ic_monthly.json", _DH_FROZEN),
    ("score_diagnostics", "score_diagnostics.json", _DH_FROZEN),
    # P1-6 R1-full — decile monotonicity over the frozen score surface; the
    # returns come from the SAME frozen research panels (display-lane
    # derivation, zero-clock), so it advances with the frozen artifacts.
    ("ic_deciles", "ic_deciles.json", _DH_FROZEN),
    ("pick_conviction", "pick_conviction.json", _DH_FROZEN),
    ("model_health", "model_health.json", _DH_FROZEN),
    ("calibration_reliability", "calibration_reliability.json", _DH_FROZEN),
    ("power_floor", "power_floor.json", _DH_FROZEN),
    ("sigma_survey", "sigma_survey.json", _DH_FROZEN),
    ("bps_sweep", "bps_sweep.json", _DH_FROZEN),
    ("evidence", "evidence.json", _DH_FROZEN),
    ("stock_universe", "stock_universe.json", _DH_FROZEN),
    ("themes", "themes.json", _DH_DAILY),
    ("theme_signals", "theme_signals.json", _DH_DAILY),
    ("market_context", "market_context.json", _DH_DAILY),
    ("macro_drivers", "macro_drivers.json", _DH_DAILY),
    ("taco", "taco.json", _DH_DAILY),
    ("freight_taco", "freight_taco.json", _DH_CADENCE),
    ("companies_dir", "companies_dir.json", _DH_CADENCE),
    ("korea_proxy", "korea_proxy.json", _DH_CADENCE),
    ("form4", "form4.json", _DH_DAILY),
    ("form8k", "form8k.json", _DH_DAILY),
    ("news_feed", "news_feed.json", _DH_DAILY),
    ("executives", "executives.json", _DH_DAILY),
    ("ipo", "ipo.json", _DH_DAILY),
    ("form_d", "form_d.json", _DH_DAILY),
    ("form_def14a", "def14a.json", _DH_DAILY),
    ("def14a_persons", "def14a_persons.json", _DH_DAILY),
    ("filing_stream", "filing_stream.json", _DH_DAILY),
    ("politician_trades", "politician_trades.json", _DH_DAILY),
    ("politician_trades_tx", "politician_trades_tx.json", _DH_DAILY),
    ("party_index", "party_index.json", _DH_DAILY),
    ("lineage_graph", "lineage_graph.json", _DH_DAILY),
    ("reddit", "reddit.json", _DH_DAILY),
    ("reddit_trending", "reddit_trending.json", _DH_DAILY),
    ("headline_provenance", "headline_provenance.json", _DH_DAILY),
    ("ledger_audit", "ledger_audit.json", _DH_DAILY),
    # Horizon-robustness sweep summary — derived from a TRACKED exploratory
    # ledger row, so it only moves when the sweep itself is re-run. frozen,
    # honestly: the daily lane deliberately never advances it (advancing would
    # mean re-running an exploratory sweep = rerun-to-significance territory).
    ("horizon_robustness", "horizon_robustness.json", _DH_FROZEN),
    # TASK-H4 — machine-readable card of the frozen confirmatory model
    # (identity/data/model/eval/results/governance), hash-pinned; zero-clock,
    # so it only changes when the frozen artifacts themselves do.
    ("model_card", "model_card.json", _DH_FROZEN),
    # TASK-H5 — SR 11-7 style model inventory: every confirmatory:first run in
    # the tracked ledger reconciled against its frozen run directory, plus the
    # config-only commits listed honestly. Zero-clock; moves only when the
    # ledger or the frozen artifacts themselves do.
    ("model_inventory", "model_inventory.json", _DH_FROZEN),
    ("cot", "cot.json", _DH_CADENCE),
    ("smart_money", "smart_money.json", _DH_CADENCE),
    ("stakes_13g", "stakes_13g.json", _DH_DAILY),
    ("ark", "ark.json", _DH_DAILY),
    ("theme_etfs", "theme_etfs.json", _DH_DAILY),
    ("form13f", "form13f.json", _DH_CADENCE),
    ("form13f_stars", "form13f-stars.json", _DH_CADENCE),
    ("filers13f", "filers13f.json", _DH_CADENCE),
    # Method library over repo docs — advances on the repo's own documentation
    # cadence (a doc commit), never on market data.
    ("knowledge_shelf", "knowledge_shelf.json", _DH_CADENCE),
    ("evidence_matrix", "evidence_matrix.json", _DH_CADENCE),
    # P1-5 — LLM provider knowledge-vintage panel: frozen cutoff + probe
    # boundary + drift-check verdicts. Zero-clock from committed files; moves
    # only on a deliberate probe/contracts commit.
    ("provider_vintage", "provider_vintage.json", _DH_CADENCE),
]


# key → the panel's exported row list field (its natural "how many rows does
# this panel carry" count). Panels that are indices/series rather than row
# tables (metrics, market_context, macro_drivers, …) carry no entry → rows
# None. The count is computed from the ACTUAL committed payload — never a
# static literal — so a collapsed/empty export honestly collapses the count.
_DH_ROWS_LIST: dict[str, str] = {
    "sector_breakdown": "all_sectors",
    "picks_backtest": "months",
    "pick_conviction": "series",
    "power_floor": "looks",
    "sigma_survey": "rows",
    "stock_universe": "stocks",
    "themes": "themes",
    "companies_dir": "companies",
    "form4": "recent",
    "form8k": "events",
    "news_feed": "items",
    "executives": "events",
    "ipo": "filings",
    "form_d": "filings",
    "form_def14a": "filings",
    "def14a_persons": "boards",
    "filing_stream": "filings",
    "reddit": "picks",
    "reddit_trending": "tickers",
    "ledger_audit": "entries",
    "cot": "markets",
    "smart_money": "recent_filings",
    "stakes_13g": "filings",
    "ark": "funds",
    "theme_etfs": "funds",
    "form13f": "managers",
    "form13f_stars": "stars",
    "filers13f": "filers",
    "knowledge_shelf": "docs",
    "evidence_matrix": "docs",
    "lineage_graph": "edges",
}


def _dh_rows(key: str, payload) -> int | None:
    """Natural row count of the panel's exported table (None = not a table).

    Root-list panels (picks / shorts / ic_monthly / bps_sweep / evidence) count
    the list itself; nested-list panels count the mapped field; dict-shaped
    tables (politician trades, tx) are special-cased. Always len() of the real
    exported objects — never a payload-declared total, so the count can only
    claim what the JSON actually carries.
    """
    if isinstance(payload, list):
        return len(payload)
    if not isinstance(payload, dict):
        return None
    if key == "politician_trades":
        rows = (payload.get("house") or {}).get("filings")
        return len(rows) if isinstance(rows, list) else None
    if key == "politician_trades_tx":
        rows = payload.get("transactions")
        return len(rows) if isinstance(rows, list) else None
    if key == "theme_signals":
        sig = payload.get("signals")
        return len(sig) if isinstance(sig, dict) else None
    field = _DH_ROWS_LIST.get(key)
    if not field:
        return None
    rows = payload.get(field)
    return len(rows) if isinstance(rows, list) else None


def _dh_last_month_of_series(panel: dict) -> str | None:
    latest = None
    for series in panel.get("series", {}).values():
        for pt in series:
            if pt.get("month") and (latest is None or pt["month"] > latest):
                latest = pt["month"]
    return latest


def _dh_as_of(key: str, fname: str) -> str | None:
    """Extract each panel's own observation date. null = no date carried."""
    p = _dh_read(fname)
    if p is None:
        return None
    if key == "metrics":
        return p.get("latest_month")
    if key in {"picks", "shorts"}:
        pm = _dh_read("picks_meta.json")
        return pm.get("latest_date") if isinstance(pm, dict) else None
    if key == "picks_meta":
        return p.get("latest_date")
    if key == "sector_breakdown":
        dates = [d for d in p.get("latest_dates", {}).values() if d]
        return max(dates) if dates else None
    if key == "picks_backtest":
        months = [m.get("month") for m in p.get("months", []) if m.get("month")]
        return months[-1] if months else None
    if key == "ic_monthly":
        rows = [r.get("month") for r in p if isinstance(r, dict) and r.get("month")]
        return rows[-1] if rows else None
    if key == "score_diagnostics":
        # Same root-list shape as ic_monthly; rows sort by month first, so the
        # last row's month is the newest observed month.
        rows = [r.get("month") for r in p if isinstance(r, dict) and r.get("month")]
        return rows[-1] if rows else None
    if key == "calibration_reliability":
        # Datable from the payload itself: the newest month across every
        # region's walk-forward series (us/cn series carry `month` keys).
        months = [
            row.get("month")
            for region in (p.get("regions") or {}).values()
            if isinstance(region, dict)
            for row in region.get("series", [])
            if isinstance(row, dict) and row.get("month")
        ]
        return max(months) if months else None
    if key == "pick_conviction":
        latest = p.get("latest")
        return latest.get("date") if latest else None
    if key == "stock_universe":
        dates = [d for d in p.get("as_of", {}).values() if d]
        return max(dates) if dates else None
    if key == "themes":
        freshness = p.get("freshness")
        if freshness:
            return freshness.get("latest")
        return p.get("as_of_date")
    if key == "theme_signals":
        return p.get("as_of_date")
    if key == "market_context":
        dr = p.get("date_range", [])
        return dr[-1] if dr else None
    if key == "macro_drivers":
        return _dh_last_month_of_series(p)
    if key == "taco":
        return p.get("latest_date")
    if key == "freight_taco":
        # as_of = latest Freight TSI reference month (BTS publishes ~mid-month
        # for the month prior — advances on the source's monthly rhythm).
        return p.get("as_of")
    if key == "korea_proxy":
        return p.get("as_of")
    if key == "form4":
        recent = p.get("recent", [])
        return recent[0].get("date") if recent else None
    if key == "form8k":
        return p.get("as_of")
    if key == "news_feed":
        # as_of = latest GDELT first-seen stamp (ISO Z); [:10] downstream.
        return p.get("as_of")
    if key == "executives":
        return p.get("as_of")
    if key == "ipo":
        return p.get("as_of")
    if key == "form_d":
        return p.get("as_of")
    if key == "form_def14a":
        return p.get("as_of")
    if key == "def14a_persons":
        return p.get("as_of")
    if key == "filing_stream":
        return p.get("as_of")
    if key == "ark":
        return p.get("as_of")
    if key == "theme_etfs":
        return p.get("as_of")
    if key == "reddit_trending":
        ts = p.get("as_of")
        return ts.split("T")[0] if ts else None
    if key == "politician_trades":
        # as_of = latest as-filed FilingDate carried by the bulk FD.xml index.
        return p.get("as_of")
    if key == "politician_trades_tx":
        # as_of = latest filing date among the filings the transactions parse.
        return p.get("as_of")
    if key == "cot":
        return p.get("latest_date")
    if key == "smart_money":
        return p.get("latest_date")
    if key == "stakes_13g":
        return p.get("as_of")
    if key == "form13f":
        return p.get("as_of")
    if key == "filers13f":
        return p.get("as_of")
    if key == "lineage_graph":
        # as_of = max of the four source panels' own as_of strings.
        return p.get("as_of")
    if key == "knowledge_shelf":
        # as_of = newest last-commit date among the cataloged docs.
        return p.get("as_of")
    if key == "evidence_matrix":
        # as_of = newest ledger-row ts among the five claims.
        return p.get("as_of")
    if key == "headline_provenance":
        ts = p.get("result_ts")
        return ts.split("T")[0] if ts else None
    if key == "horizon_robustness":
        # as_of = the sweep row's own ledger ts (the result's birth stamp, not
        # the export clock) — date-only like headline_provenance.
        ts = p.get("source_ts")
        return ts.split("T")[0] if ts else None
    if key == "model_card":
        # as_of = the frozen run's own ts (meta.json ts via identity.run_ts),
        # date-only — never the export clock (the card is zero-clock by design).
        identity = p.get("identity")
        ts = identity.get("run_ts") if isinstance(identity, dict) else None
        return ts.split("T")[0] if ts else None
    if key == "model_inventory":
        # as_of = the newest relevant LEDGER row ts the inventory covers
        # (freeze/result/config-only rows; the panel's own as_of field),
        # date-only — never the export clock (zero-clock by design).
        ts = p.get("as_of")
        return ts.split("T")[0] if ts else None
    # model_health / calibration_reliability / power_floor / sigma_survey /
    # bps_sweep / evidence / reddit / ledger_audit: no observation date field.
    return None


# Planned-but-not-built panels (honest disclosure, mirrors the reference site's
# x-status: planned pattern): nothing is fetched, parsed or served for these
# keys today. Shared by data_health (key + note) and api_catalog (planned
# endpoints) from ONE definition so the two can never drift apart.
_PLANNED_PANELS: list[dict[str, str]] = [
    # politician-trades SHIPPED 2026-08-21 (politician_trades panel, House PTR
    # filing-stream level — 7-gate PASS in docs/data-intake-congress-stock-act.md)
    # — graduated out of planned into a live panel. List kept (empty) so the
    # shared data_health/api_catalog definition stays the single source of truth.
]


def _dh_days_since(date_str: str | None) -> int | None:
    """Whole days between today (UTC) and a YYYY-MM-DD[*] panel date."""
    if not date_str:
        return None
    try:
        d = datetime.strptime(str(date_str)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None
    return (datetime.now(timezone.utc).date() - d).days


def _source_health() -> dict:
    """Field-level quality metrics for sources with known gaps (counted)."""
    sm = _dh_read("smart_money.json") or {}
    recent = sm.get("recent_filings") or []
    sg = _dh_read("stakes_13g.json") or {}
    sg_filings = sg.get("filings") or []
    reddit = _dh_read("reddit.json") or {}
    picks = reddit.get("picks") or []
    cot = _dh_read("cot.json") or {}
    return {
        "smart_money": {
            "ticker_null": sum(1 for r in recent if not r.get("ticker")),
            "n_recent": len(recent),
            "days_since_latest": _dh_days_since(sm.get("latest_date")),
            "pct_now_null": sum(1 for r in recent if r.get("pct_now") is None),
        },
        "stakes_13g": {
            "ticker_null": sum(1 for r in sg_filings if not r.get("ticker")),
            "filer_unresolved": sum(
                1 for r in sg_filings if str(r.get("filer", "")).startswith("(")
            ),
            "n_filings": len(sg_filings),
            "days_since_latest": _dh_days_since(sg.get("as_of")),
            "pct_now_null": sum(1 for r in sg_filings if r.get("pct_now") is None),
        },
        "reddit": {
            "bull_ratio_null": sum(1 for p in picks if p.get("bull_ratio") is None),
            "n_picks": len(picks),
        },
        "cot": {
            "weeks_since_latest": (
                None if _dh_days_since(cot.get("latest_date")) is None
                else _dh_days_since(cot.get("latest_date")) // 7
            ),
        },
    }


def export_data_health() -> None:
    """Freshness + provenance map of every terminal panel (display-only).

    Classifies each committed JSON into frozen / daily / cadence and reads its
    as_of from the panel's own fields. This is the structural, always-current
    answer to "why is this number not updating": frozen panels advancing would
    BE the leakage (rerun-to-significance); the map makes that contract visible
    instead of asking visitors to infer it from scattered as_of chips.
    """
    panels = []
    for key, fname, category in _DATA_HEALTH_MANIFEST:
        as_of = _dh_as_of(key, fname)
        # snapshot_ts = when this panel's committed JSON was last written by the
        # export lane (proxy for "refresh lane touched it"), distinct from the
        # panel's own data as_of.
        payload = _dh_read(fname)
        snap = payload.get("snapshot_ts") if isinstance(payload, dict) else None
        if isinstance(payload, list):
            snap = None
        panels.append({
            "key": key,
            "file": fname,
            "category": category,
            "as_of": as_of,
            "exported_at": snap.split("T")[0] if snap else None,
            "present": payload is not None,
            # Natural row count of the exported table (None = index/series
            # panel, or panel absent) — directory-scale scale stats for the
            # terminal home read this instead of importing heavy panels.
            "rows": _dh_rows(key, payload),
        })
    summary = {
        "n_panels": len(panels),
        "n_frozen": sum(1 for p in panels if p["category"] == _DH_FROZEN),
        "n_daily": sum(1 for p in panels if p["category"] == _DH_DAILY),
        "n_cadence": sum(1 for p in panels if p["category"] == _DH_CADENCE),
    }
    payload = {
        "status": "ok",
        "panels": panels,
        "summary": summary,
        "source_health": _source_health(),
        "planned": [
            {"key": p["key"], "note": p["note"]} for p in _PLANNED_PANELS
        ],
        "methodology": (
            "Freshness/provenance map of every terminal panel. frozen = derived "
            "from frozen OOS artifacts (ledger #49 lineage): the daily lane "
            "deliberately does NOT advance these — recomputing them from newer "
            "data would be rerun-to-significance. daily = recomputed by each CI "
            "refresh from live caches. cadence = advances on its source's "
            "publication rhythm (CFTC weekly, price caches ~5-day grace, EDGAR "
            "filing rhythm). as_of is read from each panel's own timestamp "
            "fields; null = the panel carries no observation date (static "
            "research artifact). rows is the len() of the panel's exported "
            "row list — computed from the committed payload, never a declared "
            "total; null = index/series panel with no natural row table (the "
            "terminal home's directory-scale counts render from it). "
            "The only legal way frozen numbers move "
            "forward: E3 forward-live accumulation or a new pre-registered "
            "phase. source_health quantifies field-level quality on the "
            "committed JSONs (smart_money ticker nulls = filings on unlisted "
            "targets honestly left empty; reddit bull_ratio nulls = sentiment "
            "not yet gradable in the accumulating window; cot staleness in "
            "weeks vs the Friday publication rhythm). planned lists panels "
            "that are NOT built — no fetcher, no data, no endpoint payload — "
            "disclosed so the panel count is never mistaken for coverage."
        ),
    }
    (WEB / "data_health.json").write_text(json.dumps(_stamp(payload), indent=2))


# --- API catalog (public static data API over the committed panels) ----------
#
# Imitation of the reference datahub discipline (learned from its /api-docs):
# every data path carries provenance metadata — for Aionis that means the
# 7-gate intake facts (license + primary source) plus the freshness class.
# The panels stay verbatim JSON; this catalog is the machine-readable index.

# key → (license, primary source). Mirrors docs/data-intake-*.md; keep in sync.
_API_LICENSE: dict[str, tuple[str, str]] = {
    "metrics": ("Aionis research artifacts (repo PolyForm-NC)", "frozen OOS scores, ledger #49 lineage"),
    "picks": ("Aionis research artifacts (repo PolyForm-NC)", "frozen OOS scores + Platt calibration"),
    "shorts": ("Aionis research artifacts (repo PolyForm-NC)", "frozen OOS scores + Platt calibration"),
    "picks_meta": ("Aionis research artifacts (repo PolyForm-NC)", "calibration meta on realized OOS pairs"),
    "sector_breakdown": ("Aionis research artifacts (repo PolyForm-NC)", "frozen OOS scores by sector"),
    "picks_backtest": ("Aionis research artifacts (repo PolyForm-NC)", "realized OOS picks vs base, 131 months"),
    "ic_monthly": ("Aionis research artifacts (repo PolyForm-NC)", "confirmatory monthly rank-IC series"),
    "ic_deciles": (
        "Aionis research artifacts (repo PolyForm-NC)",
        "decile monotonicity of the frozen OOS score surface (label-convention forward returns)",
    ),
    "score_diagnostics": (
        "Aionis research artifacts (repo PolyForm-NC)",
        "confirmatory OOS cross-sectional score diagnostics (display-only derivation)",
    ),
    "pick_conviction": ("Aionis research artifacts (repo PolyForm-NC)", "cross-sectional score dispersion"),
    "model_health": ("Aionis research artifacts (repo PolyForm-NC)", "PSI + rolling IC on realized OOS"),
    "calibration_reliability": ("Aionis research artifacts (repo PolyForm-NC)", "walk-forward calibration audit"),
    "power_floor": ("Aionis research artifacts (repo PolyForm-NC)", "sigma survey / power analysis"),
    "sigma_survey": ("Aionis research artifacts (repo PolyForm-NC)", "observed vs pure-noise sigma"),
    "bps_sweep": ("Aionis research artifacts (repo PolyForm-NC)", "net-cost sensitivity sweep"),
    "evidence": ("Aionis research artifacts (repo PolyForm-NC)", "research ledger evidence table"),
    "stock_universe": ("Aionis research artifacts (repo PolyForm-NC)", "per-stock frozen readout over OOS scores"),
    "themes": (
        "Tiingo/Alpaca free tier (vendor ToS, display-only) + GDELT open data",
        "daily prices, fundamentals, GDELT news sentiment, ALFRED macro",
    ),
    "theme_signals": (
        "Tiingo/Alpaca free tier (vendor ToS, display-only) + GDELT open data",
        "per-theme signal aggregates on the display panel",
    ),
    "market_context": (
        "Tiingo/Alpaca free tier (vendor ToS, display-only) + FRED (public domain)",
        "equal-weight index monthly series + VIX + labeled events",
    ),
    "macro_drivers": ("FRED/ALFRED — U.S. Government public domain", "CPI, payrolls, rates, DFF vintages"),
    "taco": ("FRED (public domain) + labeled public news events", "VIX monthly + Trump-policy event table"),
    "freight_taco": (
        "U.S. Bureau of Transportation Statistics — public domain",
        "Freight TSI monthly index (data.bts.gov Socrata) + BLS CES truck "
        "employment via FRED; disclosed satellite-TACO degradation proxy",
    ),
    "korea_proxy": (
        "U.S. Federal Reserve (FRED DEXKOUS) — public domain",
        "Korea risk-appetite proxy: USD/KRW weekly + 52w stress position "
        "(NOT margin financing — the option-C degraded equivalent; evidence "
        "chain in archive/krx-probes)",
    ),
    "form4": ("U.S. SEC EDGAR — public domain", "Form 4 XML, filed-date PIT"),
    "form8k": ("U.S. SEC EDGAR — public domain", "Form 8-K primary docs, filed-date PIT, item-classified"),
    "executives": (
        "U.S. SEC EDGAR — public domain",
        "Form 8-K Item 5.02 officer-changes stream (derived from form8k, "
        "filed-date PIT; person-level extraction deferred)",
    ),
    "ipo": (
        "U.S. SEC EDGAR — public domain",
        "IPO registration/pricing stream (S-1/S-1/A + 424B4) via EFTS "
        "form-level queries, filed-date PIT; offer terms not extracted",
    ),
    "form_d": (
        "U.S. SEC EDGAR — public domain",
        "Form D exempt-offering notices (D + D/A) via EFTS form-level "
        "queries, filed-date PIT; offering amounts not extracted",
    ),
    "form_def14a": (
        "U.S. SEC EDGAR — public domain",
        "DEF 14A proxy statements via EFTS form-level queries, filed-date "
        "PIT; director/executive names, compensation, ownership not parsed "
        "(person-level extraction deferred)",
    ),
    "def14a_persons": (
        "U.S. SEC EDGAR — public domain",
        "DEF 14A primary documents (newest ~150 filings), conservative "
        "tiered director/officer name+role parsing, filed-date PIT; unparsed "
        "documents yield honest nulls (never guessed)",
    ),
    "filing_stream": (
        "U.S. SEC EDGAR — public domain",
        "unified cross-form feed (8-K / 10-K / 10-Q / S-1 family / 4 / D via "
        "direct EFTS root-form queries; SC 13D / SC 13G via the daily index "
        "lanes — EFTS froze on Schedule 13), filed-date PIT",
    ),
    "politician_trades": (
        "U.S. House Clerk — public domain",
        "STOCK Act PTR filing index (House-only, filing-stream level; "
        "transactions remain in the source PDFs)",
    ),
    "politician_trades_tx": (
        "U.S. House Clerk — public domain",
        "STOCK Act PTR transactions parsed from the source PDFs (House-only; "
        "statutory amount bands; parse failures disclosed)",
    ),
    "party_index": (
        "Aionis-derived from U.S. House Clerk public-domain PTR parses",
        "monthly D-vs-R net-direction opposition share + trailing-90d "
        "count-weighted follow portfolios (signal lists, no returns)",
    ),
    "reddit": ("Reddit public Atom RSS — Reddit ToS, display-only", "retail mention counts, forward-only"),
    "reddit_trending": (
        "ApeWisdom free public API (apewisdom.io) — vendor ToS, display-only",
        "Reddit trending-stocks board: rank/mentions/upvotes + 24h lags, "
        "verbatim first-party fields, today-snapshot only",
    ),
    "news_feed": (
        "GDELT open data (facts; article copyright stays with publishers)",
        "GDELT Doc 2.0 artlist market headlines, seendate PIT, link-out only",
    ),
    "headline_provenance": ("Aionis append-only ledger (repo PolyForm-NC)", "ledger.jsonl freeze→result pairing"),
    "ledger_audit": ("Aionis append-only ledger (repo PolyForm-NC)", "ledger.jsonl claim-row timeline"),
    "horizon_robustness": (
        "Aionis exploratory ledger row (repo PolyForm-NC)",
        "horizon-robustness sweep summary of the frozen h=21 nulls",
    ),
    "model_card": (
        "Aionis research artifacts (repo PolyForm-NC)",
        "machine-readable model card of the frozen confirmatory Track C model",
    ),
    "model_inventory": (
        "Aionis research artifacts (repo PolyForm-NC)",
        "SR 11-7 style model inventory over the tracked ledger and frozen run directories",
    ),
    "provider_vintage": (
        "Aionis research artifacts (repo PolyForm-NC)",
        "LLM provider knowledge-vintage panel (frozen empirical cutoff + drift checks)",
    ),
    "cot": ("U.S. CFTC — public domain", "Commitments of Traders legacy futures, weekly"),
    "smart_money": ("U.S. SEC EDGAR — public domain", "13D/G filings via EFTS, filed-date PIT"),
    "companies_dir": ("SEC EDGAR public domain (17 U.S.C. §105)", "company_tickers snapshot directory"),
    "stakes_13g": (
        "U.S. SEC EDGAR — public domain",
        "SC 13G/G-A passive-stake stream via the daily crawler index "
        "(EFTS froze on Schedule 13 after 2024-12-17), filed-date PIT; "
        "ownership % / state machine not parsed",
    ),
    "form13f": ("U.S. SEC EDGAR — public domain", "13F-HR quarterly holdings XML, filed-date PIT, whole-USD values"),
    "form13f_stars": (
        "Aionis-derived from U.S. SEC EDGAR public-domain 13F parses",
        "home-card digest of the form13f panel: top-8 managers by book value "
        "(name/firm/quarter/value/top holding), count = full roster",
    ),
    "filers13f": (
        "U.S. SEC EDGAR — public domain",
        "13F filer directory: every CIK filing 13F-HR(/A) over the trailing "
        "year via EFTS quarter windows (cap-split), directory facts only",
    ),
    "lineage_graph": (
        "Aionis-derived from U.S. SEC EDGAR public domain disclosures",
        "force-camp relationship graph projected over four committed panels "
        "(13F-HR visible books x DEF 14A top-person seats x SC 13D/13G "
        "windows); pairwise co-occurrence counts only — no coordination or "
        "consortium claim, no prices/returns",
    ),
    "ark": (
        "ARK Invest official fund CSVs — publicly published daily",
        "8-ETF Full Holdings CSVs from assets.ark-funds.com (browser-verified "
        "endpoint URLs; top-10 by weight + family overlap; skips disclosed)",
    ),
    "theme_etfs": (
        "iShares/BlackRock + Global X official fund CSVs — publicly published "
        "daily",
        "10 theme-ETF holdings CSVs (iShares latest-holdings.csv endpoints + "
        "Global X dated full-holdings files; top-10 by weight + cross-fund "
        "resonance; skips disclosed)",
    ),
    "data_health": ("Aionis-generated (repo PolyForm-NC)", "freshness/provenance map over all panels"),
    "knowledge_shelf": (
        "Aionis repo docs (repo PolyForm-NC) + editorial link-out bookmarks",
        "docs/ + decisions/ method catalog with GitHub link-outs and a fixed "
        "curated public research-source list; teasers are safe slices of our "
        "own MIT docs, third-party content never copied",
    ),
    "evidence_matrix": (
        "Aionis frozen artifacts (repo PolyForm-NC)",
        "five-claim evidence matrix: machine-read differentials + ledger "
        "reconciliation + artifact sha256 pins; values are verbatim copies of "
        "the frozen confirmatory files",
    ),
}


def export_api_catalog() -> None:
    """Machine-readable index of the public static data API (display-only).

    Pairs each committed panel with its 7-gate intake facts (license, primary
    source) and its freshness class + as_of (read from data_health.json, the
    single source of truth). Consumers of the deployed JSON API get the same
    provenance discipline the terminal renders: where a number comes from,
    under what license, and whether it should be expected to advance.
    """
    dh = _dh_read("data_health.json")
    if not isinstance(dh, dict) or "panels" not in dh:
        raise FileNotFoundError("data_health.json (run export_data_health first)")
    endpoints = []
    for p in dh["panels"]:
        license_, source = _API_LICENSE.get(
            p["key"], ("unverified — do not ingest", "unknown")
        )
        endpoints.append({
            "key": p["key"],
            "file": p["file"],
            "path": f"/api/v1/panels/{p['file']}",
            "method": "GET",
            "status": "available",
            "freshness": p["category"],
            "as_of": p["as_of"],
            "license": license_,
            "source": source,
        })
    # Planned-but-not-built endpoints (honest x-status: planned disclosure —
    # same shape as available ones so consumers can branch on status alone).
    # as_of=null: no observation exists by construction.
    endpoints.extend({
        "key": pl["key"],
        "file": pl["file"],
        "path": f"/api/v1/panels/{pl['file']}",
        "method": "GET",
        "status": "planned",
        "freshness": "planned",
        "as_of": None,
        "license": pl["license"],
        "source": pl["source"],
    } for pl in _PLANNED_PANELS)
    payload = {
        "status": "ok",
        "base_note": (
            "Static JSON contract served straight from GitHub Pages — read-only, "
            "no auth, no server. Panel files are the payload verbatim; this "
            "catalog is the meta layer."
        ),
        "endpoints": endpoints,
        "live_prices": {
            "note": (
                "Live quotes are a separate display-only Cloudflare Worker; "
                "they must never feed the research pipeline."
            ),
            "paths": [
                {"method": "GET", "path": "/api/prices/us?tickers=AAPL,MSFT"},
                {"method": "GET", "path": "/api/prices/cn?tickers=sh.688041"},
            ],
            "server": "https://api.aionis-prices.workers.dev",
        },
        # Site-level static resources (round 182): first-party generated
        # index/feed artifacts, not panel payloads — documented here so the
        # public static contract has one meta layer. Counts are deliberately
        # qualitative (URL/entry counts drift with the export); the facts that
        # DON'T drift are the derivations and refresh classes.
        "site": {
            "note": (
                "Site-level static resources generated at build time from the "
                "same committed panels this catalog indexes — not data panels; "
                "carried here for one-stop discovery of the public contract."
            ),
            "resources": [
                {
                    "kind": "sitemap",
                    "path": "/sitemap.xml",
                    "method": "GET",
                    "status": "available",
                    "derivation": (
                        "One URL per exported page; per-entry lastModified "
                        "sourced from the rendered panel's as_of (route->panel "
                        "map, stock region as_of, 13F as_of), falling back to "
                        "the data_health snapshot date."
                    ),
                    "freshness": "daily",
                    "license": "Aionis display layer (first-party generated)",
                    "source": "web/src/app/sitemap.ts over committed panels",
                },
                {
                    "kind": "changes-registry",
                    "path": "/api/v1/panels/panel_changes.json",
                    "method": "GET",
                    "status": "available",
                    "derivation": (
                        "Per-panel committed-transition registry captured by "
                        "the export wrapper each run: content sha (snapshot_ts "
                        "excluded) and as_of before/after; skipped exporters "
                        "appear as honest skipped entries (retained, not ran)."
                    ),
                    "freshness": "daily",
                    "license": "Aionis display layer (first-party generated)",
                    "source": "web/src/data/aionis/panel_changes.json",
                },
                {
                    "kind": "atom-feed",
                    "path": "/atom.xml",
                    "method": "GET",
                    "status": "available",
                    "derivation": (
                        "Mirrors exactly what /news renders: the capped "
                        "(<=150) newest-prefix of news_feed.json, entry "
                        "id+link = upstream publisher URL, entry updated = "
                        "GDELT seendate, feed updated = panel as_of."
                    ),
                    "freshness": "daily",
                    "license": (
                        "Aionis display layer (first-party generated); "
                        "referenced article content belongs to its publishers"
                    ),
                    "source": "web/src/app/atom.xml/route.ts over news_feed.json",
                },
            ],
        },
        "methodology": (
            "Public static data API over the terminal's committed panels "
            "(display-only). Every endpoint carries its 7-gate intake facts: "
            "license + primary source, plus the freshness class (daily / "
            "cadence / frozen). Frozen endpoints derive from frozen OOS "
            "artifacts (ledger #49 lineage) and deliberately do NOT advance — "
            "consuming them expecting daily updates misreads the contract. "
            "Endpoints with status=planned are NOT built: the path is a "
            "reserved future location, no payload is served, as_of is null, "
            "and the license/source describe the primary source the future "
            "fetcher would use. Research ingestion of any endpoint requires "
            "the full 7-gate rubric (docs/data-intake-rubric.md); the "
            "live-prices worker is display-only and must never enter the OOS "
            "pipeline."
        ),
    }
    (WEB / "api_catalog.json").write_text(json.dumps(_stamp(payload), indent=2))
