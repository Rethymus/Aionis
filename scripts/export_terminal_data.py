"""Export aggregated data for the Next.js fintech terminal (web/src/data/aionis/).

Writes tracked JSON payloads so the terminal renders at build time (CI) without
the gitignored runs/*.parquet. Reuses ``export_quarto_data`` for the shared
payloads (evidence / power_floor / ic_monthly / sigma_survey / bps_sweep), then
adds terminal-specific picks / shorts / metrics from the confirmatory OOS scores.

Re-run whenever results change (the data/ files are committed). Writes ONLY to
web/src/data/aionis/; never touches runs/ledger.jsonl or frozen surfaces.

Usage::

    uv run python scripts/export_terminal_data.py
"""
from __future__ import annotations

import itertools
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from export.common import (
    _CALIBRATION_PANEL_COLUMNS as _CALIBRATION_PANEL_COLUMNS,
)
from export.common import (
    _LONG_PANEL_CACHE as _LONG_PANEL_CACHE,
)
from export.common import (
    WEB,
    _committed_json,
    _dh_read,
    _load_long_panel,
    _load_ticker_metadata,
    _skip_retain,
    _stamp,
    eq,
)
from export.gitio import (
    _COMMITTED_FP_CACHE as _COMMITTED_FP_CACHE,
)
from export.gitio import (
    _HEAD_READER,
)
from export.gitio import (
    _KS_GIT_DATE_CACHE as _KS_GIT_DATE_CACHE,
)
from export.gitio import (
    _committed_fingerprint as _committed_fingerprint,
)
from export.gitio import (
    _HeadBlobReader as _HeadBlobReader,
)
from export.gitio import (
    _ks_git_date as _ks_git_date,
)
from export.gitio import (
    _ks_git_date_map as _ks_git_date_map,
)
from export.gitio import (
    _panel_fingerprint as _panel_fingerprint,
)
from export.gitio import (
    _panel_fname as _panel_fname,
)
from export.panels_market import (
    _MACRO_CACHE as _MACRO_CACHE,
)
from export.panels_market import (
    _MACRO_REQUIRED_SERIES as _MACRO_REQUIRED_SERIES,
)
from export.panels_market import (
    _SM_FILER_PLACEHOLDER as _SM_FILER_PLACEHOLDER,
)
from export.panels_market import (
    _SM_PCT_METHODOLOGY as _SM_PCT_METHODOLOGY,
)
from export.panels_market import (
    _TICKER_SENTINELS as _TICKER_SENTINELS,
)
from export.panels_market import (
    _alfred_latest_series as _alfred_latest_series,
)
from export.panels_market import (
    _apply_pct as _apply_pct,
)
from export.panels_market import (
    _cleanse_ticker as _cleanse_ticker,
)
from export.panels_market import (
    _monthly_points as _monthly_points,
)
from export.panels_market import (
    _pct_status as _pct_status,
)
from export.panels_market import (
    _refresh_smart_money_recent_only as _refresh_smart_money_recent_only,
)
from export.panels_market import (
    _rows_from_daily_aggregate as _rows_from_daily_aggregate,
)
from export.panels_market import (
    _sm_committed_extra as _sm_committed_extra,
)
from export.panels_market import (
    _sm_dedup_enrich as _sm_dedup_enrich,
)
from export.panels_market import (
    _sm_norm_name as _sm_norm_name,
)
from export.panels_market import (
    _sm_ticker_maps as _sm_ticker_maps,
)
from export.panels_market import (
    export_ledger_audit,
    export_macro_drivers,
    export_market_context,
    export_reddit_meta,
    export_smart_money,
    export_stakes13g,
)
from export.panels_model import (
    _CARD_DETERMINISM_KEYS as _CARD_DETERMINISM_KEYS,
)
from export.panels_model import (
    _CARD_PREREG_DOC as _CARD_PREREG_DOC,
)
from export.panels_model import (
    _CARD_RESULT_FIELDS as _CARD_RESULT_FIELDS,
)
from export.panels_model import (
    _CARD_RESULTS_ROOT as _CARD_RESULTS_ROOT,
)
from export.panels_model import (
    _DECILE_PANELS as _DECILE_PANELS,
)
from export.panels_model import (
    _DECILE_SCORES as _DECILE_SCORES,
)
from export.panels_model import (
    _GENEALOGY_EXCERPT_CHARS as _GENEALOGY_EXCERPT_CHARS,
)
from export.panels_model import (
    _INV_DIFF_FIELDS as _INV_DIFF_FIELDS,
)
from export.panels_model import (
    _LEDGER_ROW_REF_RE as _LEDGER_ROW_REF_RE,
)
from export.panels_model import (
    _SUPERSEDE_RE as _SUPERSEDE_RE,
)
from export.panels_model import (
    MODEL_CARD_VERSION as MODEL_CARD_VERSION,
)
from export.panels_model import (
    MODEL_INVENTORY_VERSION as MODEL_INVENTORY_VERSION,
)
from export.panels_model import (
    _inv_amendment_decl as _inv_amendment_decl,
)
from export.panels_model import (
    _inv_chains as _inv_chains,
)
from export.panels_model import (
    _inv_read_diff as _inv_read_diff,
)
from export.panels_model import (
    _inv_read_meta as _inv_read_meta,
)
from export.panels_model import (
    _inv_result_digest as _inv_result_digest,
)
from export.panels_model import (
    _inv_round6 as _inv_round6,
)
from export.panels_model import (
    _sha256_file_lf as _sha256_file_lf,
)
from export.panels_model import (
    _sha256_file_raw as _sha256_file_raw,
)
from export.panels_model import (
    _sha256_line as _sha256_line,
)
from export.panels_model import (
    export_headline_provenance,
    export_horizon_robustness,
    export_ic_deciles,
    export_model_card,
    export_model_inventory,
    export_provider_vintage,
)
from export.panels_picks import (
    _build_news_theme as _build_news_theme,
)
from export.panels_picks import (
    _refresh_news_sentiment_only as _refresh_news_sentiment_only,
)
from export.panels_picks import (
    _theme_mean_signals as _theme_mean_signals,
)
from export.panels_picks import (
    _theme_monthly_series as _theme_monthly_series,
)
from export.panels_picks import (
    export_calibration_reliability,
    export_companies_dir,
    export_cot,
    export_form4,
    export_freight_taco,
    export_metrics,
    export_model_health,
    export_pick_conviction,
    export_picks,
    export_picks_backtest,
    export_sector_breakdown,
    export_taco,
    export_theme_signals,
    export_themes,
)
from export.runner import (
    _EXPORT_DELTAS as _EXPORT_DELTAS,
)
from export.runner import (
    _NEWEST_INPUT_MTIME as _NEWEST_INPUT_MTIME,
)
from export.runner import (
    _PASS2_SKIP_UNCHANGED as _PASS2_SKIP_UNCHANGED,
)
from export.runner import (
    _newest_input_mtime as _newest_input_mtime,
)
from export.runner import (
    _safe_export,
    export_panel_changes,
)
from export.shelf import (
    _KS_CATEGORIES as _KS_CATEGORIES,
)
from export.shelf import (
    _KS_CATEGORY_ORDER as _KS_CATEGORY_ORDER,
)
from export.shelf import (
    _KS_EVIDENCE_ARTIFACTS as _KS_EVIDENCE_ARTIFACTS,
)
from export.shelf import (
    _KS_META_SKIP as _KS_META_SKIP,
)
from export.shelf import (
    _KS_RESEARCH_SOURCES as _KS_RESEARCH_SOURCES,
)
from export.shelf import (
    _ks_classify as _ks_classify,
)
from export.shelf import (
    _ks_clean_line as _ks_clean_line,
)
from export.shelf import (
    _ks_evidence_artifacts as _ks_evidence_artifacts,
)
from export.shelf import (
    _ks_summary as _ks_summary,
)
from export.shelf import (
    _ks_title as _ks_title,
)
from export.shelf import (
    export_knowledge_shelf,
)

_FORM_IPO_PARQUET = Path("data/cache/form_ipo_aggregate.parquet")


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


# --- stock universe (per-stock view over the frozen OOS scores) ---------------


def export_stock_universe() -> None:
    """Per-stock aggregates over the frozen confirmatory OOS scores (display-only).

    One row per ticker in each region's latest OOS month: latest score,
    Platt-calibrated prob_up (same contract as export_picks), rank within the
    region, rank change vs the previous month, trailing-12m score series
    (aligned on a shared month grid with nulls for the other region's calendar),
    and corroboration counts joined from the smart-money / insider / retail
    panels. Powers /stock/[ticker] drill-down pages. Recomputing from newer
    data is forbidden (rerun-to-significance): the panel is a frozen-readout
    view, refreshed only when the underlying research surface legitimately
    advances (new frozen phase or E3 forward-live).
    """
    from aionis.eval.score_calibration import calibrate_latest_month

    df = pd.read_parquet("runs/track_c_confirmatory_oos_scores.parquet")
    df["date"] = pd.to_datetime(df["date"])
    meta = _load_ticker_metadata()

    us_panel = _load_long_panel("data/cache/track_b_panel.parquet")
    cn_panel = _load_long_panel("data/cache/cn_price_panel.parquet")
    calibration = calibrate_latest_month(df, us_panel, cn_panel)

    prob_lookup: dict[tuple[str, str], float] = {}
    region_latest: dict[str, pd.Timestamp] = {}
    for r, payload in calibration["regions"].items():
        if "latest" not in payload:
            continue
        region_latest[r] = pd.Timestamp(payload["latest_date"])
        for _, row in payload["latest"].iterrows():
            prob_lookup[(r, row["ticker"])] = float(row["prob_up"])

    # Shared month grid: union of each region's trailing 12 OOS months.
    month_grid: list[str] = []
    region_months: dict[str, list[pd.Timestamp]] = {}
    for r in region_latest:
        rdates = sorted(d for d in df[df["region"] == r]["date"].unique())
        region_months[r] = rdates[-12:]
    for rdates in region_months.values():
        for d in rdates:
            label = pd.Timestamp(d).strftime("%Y-%m")
            if label not in month_grid:
                month_grid.append(label)
    month_grid.sort()

    # Corroboration joins (same committed panels /confirmation renders).
    sm = _dh_read("smart_money.json") or {}
    f4 = _dh_read("form4.json") or {}
    rd = _dh_read("reddit.json") or {}
    sm_by_ticker: dict[str, list[dict]] = {}
    for f in sm.get("recent_filings", []):
        t = f.get("ticker")
        if t:
            sm_by_ticker.setdefault(t, []).append(f)
    f4_by_ticker: dict[str, list[dict]] = {}
    for f in f4.get("recent", []):
        t = f.get("ticker")
        if t:
            f4_by_ticker.setdefault(t, []).append(f)
    rd_by_ticker: dict[str, dict] = {}
    for rk in rd.get("picks", []):
        rd_by_ticker[rk["ticker"]] = rk
    # Round 205: PTR corroboration pre-aggregation — the stock pages were
    # loading the ENTIRE ~1MB politician_trades_tx stream client-side to show
    # 8 rows + a count. Join per-ticker aggregates here instead (same
    # committed-panel join pattern as smart_money/form4 above), so the stock
    # chunk can drop the dedicated PTR module entirely.
    ptx = _dh_read("politician_trades_tx.json") or {}
    ptx_by_ticker: dict[str, list[dict]] = {}
    for f in ptx.get("transactions", []):
        t = f.get("ticker")
        if t:
            ptx_by_ticker.setdefault(t, []).append(f)

    meta_idx = {}
    if not meta.empty:
        meta_idx = {
            str(row["ticker"]): (row["name"], row["sector"])
            for _, row in meta.iterrows()
        }

    stocks: list[dict] = []
    for r, latest in region_latest.items():
        r_df = df[(df["region"] == r) & (df["date"] == latest)].copy()
        if r_df.empty:
            continue
        r_df["rank"] = r_df["score"].rank(ascending=False, method="first").astype(int)
        prev_idx = sorted(df[df["region"] == r]["date"].unique()).index(latest) - 1
        prev_rank = {}
        if prev_idx >= 0:
            prev_date = sorted(df[df["region"] == r]["date"].unique())[prev_idx]
            # Region-scoped: US/CN month-ends coincide often — an unscoped date
            # filter ranks a mixed-region frame (bug found via TROW rank_change
            # 829 > n_region 492).
            prev_df = df[(df["region"] == r) & (df["date"] == prev_date)].copy()
            prev_df["r"] = prev_df["score"].rank(ascending=False, method="first").astype(int)
            prev_rank = dict(zip(prev_df["ticker"], prev_df["r"], strict=True))
        # Trailing scores aligned to the shared month grid (null = month not in
        # this region's calendar / ticker absent that month).
        hist = df[(df["region"] == r) & (df["date"].isin(region_months[r]))]
        hist_map = {
            (t, pd.Timestamp(d).strftime("%Y-%m")): float(s)
            for t, d, s in zip(hist["ticker"], hist["date"], hist["score"], strict=True)
        }
        n_region = len(r_df)
        for _, row in r_df.iterrows():
            t = str(row["ticker"])
            name, sector = meta_idx.get(t, ("", ""))
            sm_hits = sm_by_ticker.get(t, [])
            f4_hits = f4_by_ticker.get(t, [])
            rd_hit = rd_by_ticker.get(t)
            ptx_hits = ptx_by_ticker.get(t, [])
            prev = prev_rank.get(t)
            stocks.append({
                "ticker": t,
                "region": r,
                "name": name,
                "sector": sector,
                "score": round(float(row["score"]), 3),
                "prob_up": round(prob_lookup.get((r, t), 0.5), 3),
                "rank": int(row["rank"]),
                "n_region": n_region,
                "rank_change": (int(prev) - int(row["rank"])) if prev is not None else None,
                "scores": [
                    round(hist_map[(t, m)], 3) if (t, m) in hist_map else None
                    for m in month_grid
                ],
                "smart_money_n": len(sm_hits) or None,
                "smart_money_latest": sm_hits[0]["date"] if sm_hits else None,
                "form4_n": len(f4_hits) or None,
                "form4_latest": f4_hits[0]["date"] if f4_hits else None,
                "reddit_mentions": int(rd_hit["mentions"]) if rd_hit else None,
                "politician_n": len(ptx_hits) or None,
                "politician_latest": (
                    ptx_hits[0].get("transaction_date") if ptx_hits else None
                ),
                # Newest-first sample (≤8) with exactly the fields the stock
                # card renders — the full stream stays on /congress.
                "politician_sample": [
                    {
                        "member": f.get("member"),
                        "party": f.get("party"),
                        "direction": f.get("direction"),
                        "amount_range": f.get("amount_range"),
                        "transaction_date": f.get("transaction_date"),
                        "days_late": f.get("days_late"),
                        "doc_url": f.get("doc_url"),
                    }
                    for f in ptx_hits[:8]
                ] or None,
            })
    stocks.sort(key=lambda s: (s["region"], -s["score"]))
    if not stocks:
        committed_su = _committed_json("stock_universe.json")
        if committed_su and committed_su.get("stocks"):
            # Degenerate calibration (price-panel caches absent locally) wrote
            # n_stocks=0 on 2026-08-22 and cost a restore — retain the frozen
            # universe instead (it only legitimately advances with a new
            # frozen phase / E3, never from cache availability).
            _skip_retain("stock_universe", "empty universe (calibration degenerate)")
            return
    payload = {
        "status": "ok",
        "as_of": {r: pd.Timestamp(d).strftime("%Y-%m-%d") for r, d in region_latest.items()},
        "n_stocks": len(stocks),
        "months": month_grid,
        # PTR panel year the corroboration sample derives from (round 205) —
        # carried here so stock pages never load the PTR stream for one int.
        "politician_year": ptx.get("year") if ptx.get("status") == "ok" else None,
        "stocks": stocks,
        "methodology": (
            "Per-stock view assembled from the frozen confirmatory OOS scores "
            "(ledger #49 lineage) — display-only. score / prob_up / rank are the "
            "frozen model readout for each region's latest OOS month (US and CN "
            "PIT calendars differ; see as_of per region). prob_up = "
            "Platt-calibrated P(forward month up) on realized OOS history — NOT "
            "investment advice; the research verdict is NULL (combined rank-IC "
            "−0.0088), so probabilities cluster near the base rate. The "
            "trailing series is the model's own monthly cross-sectional score "
            "for this ticker. Corroboration counts join the smart-money (13D), "
            "insider (Form 4), retail (Reddit) and politician-PTR panels by "
            "ticker (PTR as a ≤8-row newest sample + count, round 205 — the "
            "full stream stays on /congress). This panel "
            "must NOT be recomputed from newer data (rerun-to-significance): it "
            "advances only with a new frozen phase or E3 forward-live."
        ),
    }
    # Compact separators: 1,421 per-stock rows with trailing series would be
    # ~1MB pretty-printed; compact keeps the dedicated stock-page chunk lean.
    (WEB / "stock_universe.json").write_text(
        json.dumps(_stamp(payload), separators=(",", ":"), allow_nan=False)
    )


def export_form13f() -> None:
    """SEC 13F-HR star-manager quarterly holdings (display-only, exploratory).

    Reads ``data/cache/form13f_aggregate.parquet`` (gitignored; produced by
    ``scripts/form13f_fetch.py`` — the verified celebrity-manager registry ×
    the 2 most
    recent distinct report quarters). Public domain (17 U.S.C. §105);
    filing-date PIT; quarterly cadence; ``value`` as filed in the EDGAR 2014+
    XML (whole USD). Issuer→ticker links are EXACT normalized-name matches
    (case/punctuation/apostrophes/legal suffixes — see
    ``aionis.ingest.form13f.normalize_issuer_name``) against two offline
    sources: the terminal's committed US stock universe, then the SEC
    ``company_tickers.json`` snapshot cached by ``aionis.ingest.cik_resolver``
    (multi-CIK ambiguous names dropped — no fuzzy guessing). As-filed
    abbreviations ("BANK OF AMER CORP") and truncated 20-char legacy names
    stay unmatched and render as plain text (honest partial coverage).
    ``category`` (value/growth/activist/macro/quant/china_background/other) is
    editorial curation written in the fetch registry — NOT a SEC data-source
    field (disclosed in the methodology string).
    """
    from aionis.ingest.form13f import (
        build_issuer_ticker_map,
        compute_changes,
        normalize_issuer_name,
    )

    fp = Path("data/cache/form13f_aggregate.parquet")
    if not fp.exists():
        # CI fresh checkout / fetch failed: preserve the tracked JSON, don't
        # overwrite real data with an empty awaiting payload.
        print(
            "[export-terminal] SKIP form13f: data/cache/form13f_aggregate.parquet "
            "not present (tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    df = pd.read_parquet(fp)

    # CUSIP→ticker is not available from EDGAR; link by normalized issuer NAME
    # instead. Layer 1 — the committed US stock universe (smallest ticker wins
    # a share-class collision, e.g. GOOG vs GOOGL — disclosed limitation).
    su = _dh_read("stock_universe.json") or {}
    name_to_ticker: dict[str, str] = {}
    for s in su.get("stocks", []):
        if s.get("region") != "us" or not s.get("name"):
            continue
        key = normalize_issuer_name(s["name"])
        if not key:
            continue
        if key not in name_to_ticker or str(s["ticker"]) < name_to_ticker[key]:
            name_to_ticker[key] = str(s["ticker"])

    # Layer 2 — the SEC company_tickers snapshot (current, NOT as-of-filing;
    # a display label + stock-page link only, never a research input). Names
    # claimed by 2+ CIKs are dropped as ambiguous by build_issuer_ticker_map.
    raw_fp = Path("data/cache/cik_resolver_raw.json")
    if raw_fp.exists():
        try:
            snap = json.loads(raw_fp.read_text(encoding="utf-8"))
            edgar_map = build_issuer_ticker_map(
                [
                    (str(v["title"]), int(v["cik_str"]), str(v["ticker"]))
                    for v in snap.values()
                    if isinstance(v, dict) and v.get("ticker") and v.get("title")
                ]
            )
        except (json.JSONDecodeError, AttributeError, ValueError):
            edgar_map = {}
    else:
        edgar_map = {}

    def _ticker_for(issuer: str) -> str | None:
        key = normalize_issuer_name(issuer)
        return name_to_ticker.get(key) or edgar_map.get(key)

    manager_payloads: list[dict] = []
    for cik, sub in df.groupby("cik"):
        quarters = sorted(sub["quarter"].unique(), reverse=True)
        cur_lines = sub[sub["quarter"] == quarters[0]]
        # One issuer may span several as-filed lines (multiple otherManager
        # tranches); merge same-(cusip, option) lines into one position so
        # top10 / n_positions count POSITIONS, not tranche rows. Keyed on
        # CUSIP+option (NOT title_class): the same CUSIP is the same security,
        # and filers' class-label strings drift across quarters.
        cur = (
            cur_lines.groupby(["cusip", "option_type"], as_index=False)
            .agg(
                issuer=("issuer", "first"),
                title_class=("title_class", "first"),
                value_usd=("value_usd", "sum"),
                shares=("shares", "sum"),
            )
        )
        prev = sub[sub["quarter"] == quarters[1]] if len(quarters) > 1 else pd.DataFrame()
        total_value = float(cur["value_usd"].sum())
        # Up to 50 positions (the whole book for most 13F filers) — the
        # reference-alignment visible-book granularity; concentration math and
        # the /stock holders reverse-lookup both consume the same list.
        positions = []
        for _, r in cur.nlargest(50, "value_usd").iterrows():
            positions.append({
                "issuer": str(r["issuer"]),
                "cusip": str(r["cusip"]),
                "title": str(r.get("title_class", "")),
                "option": str(r.get("option_type", "")),
                "value": round(float(r["value_usd"]), 0),
                "shares": round(float(r["shares"]), 0),
                "pct": round(float(r["value_usd"]) / total_value * 100.0, 2) if total_value else 0.0,
                "ticker": _ticker_for(str(r["issuer"])),
            })
        changes = []
        for ch in compute_changes(prev, cur)[:20]:
            changes.append({
                "issuer": ch["issuer"],
                "cusip": ch["cusip"],
                "title": ch["title"],
                "option": ch["option"],
                "direction": ch["direction"],
                "delta_pct": ch["delta_pct"],
                # Whole-USD value delta (cur − prev, both sides kept by the
                # frame diff): full position value for new/exited, plain
                # difference for increased/reduced (sign may oppose delta_pct
                # on price drift).
                "delta_value": round(float(ch["delta_value"]), 0),
                "ticker": _ticker_for(ch["issuer"]),
            })
        manager_payloads.append({
            "cik": f"{int(cik):010d}",
            "name": str(sub["manager_name"].iloc[0]),
            "zh_name": (
                zh if (zh := sub["zh_name"].iloc[0]) is not None and str(zh) != "nan" else None
            ) if "zh_name" in sub else None,
            "category": (
                str(cat) if pd.notna(cat := sub["category"].iloc[0]) else "other"
            ) if "category" in sub else "other",
            "quarter": str(quarters[0]),
            "filed": str(cur_lines["filing_date"].max()),
            "n_positions": int(len(cur)),
            "total_value": round(total_value, 0),
            "positions": positions,
            "changes": changes,
        })

    # Biggest portfolio first (display ordering; deterministic on ties).
    manager_payloads.sort(key=lambda m: (-m["total_value"], m["cik"]))
    n_linked = sum(
        1
        for m in manager_payloads
        for h in m["positions"]
        if h["ticker"]
    )
    n_top = sum(len(m["positions"]) for m in manager_payloads)
    cat_counts: dict[str, int] = {}
    for m in manager_payloads:
        cat_counts[m["category"]] = cat_counts.get(m["category"], 0) + 1
    payload = {
        "status": "ok",
        "as_of": str(df["quarter"].max()),
        "managers": manager_payloads,
        "ticker_coverage": f"{n_linked}/{n_top}",
        "category_counts": cat_counts,
        "methodology": (
            "SEC Form 13F-HR quarterly institutional holdings — the legally "
            "mandated public report (public domain, 17 U.S.C. §105) every "
            "institutional manager with >=US$100M discretion must file within "
            "45 days of quarter-end. Panel shows a bounded curated subset of "
            "star managers (CIKs verified against EDGAR submissions JSON; "
            "registry re-verified on each admission, latest 2026-08-28; "
            "candidates not verifiable as actively filing — e.g. "
            "Scion, Greenlight, Omega Advisors, Pabrai — were honestly "
            "dropped), latest quarter top-10 holdings plus "
            "quarter-over-quarter frame diff (new/increased/reduced/exited on "
            "share counts, with a whole-USD value delta = current − prior "
            "quarter as-filed value; full position value on new/exited, and "
            "on increased/reduced the value sign may oppose the share move — "
            "price drift). Values are as filed in the EDGAR 2014+ "
            "information-table XML (whole USD — the 'expressed in thousands' "
            "note is the legacy HTML rendering); same-(CUSIP, class, option) "
            "tranches merged into one position; shares as filed (SH lines; "
            "option lines flagged PUT/CALL). Filing-date point-in-time; "
            "amendments supersede (latest filing per report quarter wins). "
            "Issuer→ticker links are exact normalized-name matches "
            "(case/punctuation/apostrophes/legal suffixes) against the "
            "terminal's US stock universe and the SEC company_tickers "
            "snapshot (current, not as-of-filing; ambiguous multi-entity "
            "names dropped) — EDGAR infotables carry CUSIPs, not tickers, "
            "and as-filed abbreviations stay unmatched plain text. The "
            "value/growth/activist/macro/quant/china_background/other "
            "category tags are HUMAN-CURATED editorial metadata written in "
            "the fetch registry — they do NOT exist in any SEC data source. "
            "Display-only, not a research claim; NOT part of any OOS "
            "pipeline."
        ),
    }
    (WEB / "form13f.json").write_text(json.dumps(_stamp(payload), indent=2, default=str))
    print(
        f"[export-terminal] form13f: {len(manager_payloads)} managers, "
        f"as_of {payload['as_of']}, ticker link coverage {payload['ticker_coverage']}",
        flush=True,
    )


def export_form13f_stars() -> None:
    """Home-page star-investors DIGEST — top managers by book value.

    The full form13f panel is a dedicated heavy module (~650KB, loaded only by
    /institutions + /manager). The home 明星投资人 card needs six rows and a
    count, so this digest derives them from the COMMITTED form13f.json at
    export time (idempotent, zero network, zero parquet deps) — the landing
    page never pays for the full book. Fields mirror the panel verbatim; the
    count is the full manager roster so the card's header stays honest.
    """
    panel = _dh_read("form13f.json")
    if not panel or panel.get("status") != "ok" or not panel.get("managers"):
        print("[export-terminal] SKIP form13f_stars: form13f.json absent/empty", flush=True)
        return
    stars = []
    for m in sorted(panel["managers"], key=lambda x: -(x.get("total_value") or 0))[:8]:
        top = m.get("positions") or []
        stars.append(
            {
                "cik": m["cik"],
                "name": m["name"],
                "zh_name": m.get("zh_name"),
                "quarter": m.get("quarter"),
                "total_value": m.get("total_value"),
                "top_issuer": top[0].get("issuer") if top else None,
                "top_ticker": top[0].get("ticker") if top else None,
            }
        )
    payload = {
        "status": "ok",
        "as_of": panel.get("as_of"),
        "n_managers": len(panel["managers"]),
        "stars": stars,
        "methodology": "Top-manager digest for the home star-investors card — "
        "derived from the committed form13f panel (same SEC EDGAR public-domain "
        "13F-HR parses) at export time: top 8 by total book value, fields "
        "verbatim, count = the full curated roster. Display-only digest, not a "
        "separate data source; NOT part of any OOS pipeline.",
    }
    (WEB / "form13f-stars.json").write_text(json.dumps(_stamp(payload), default=str))
    print(f"[export-terminal] form13f_stars: top {len(stars)} of {payload['n_managers']}", flush=True)


def export_form8k() -> None:
    """SEC Form 8-K material-event stream (display-only, exploratory).

    Reads ``data/cache/form8k_aggregate.parquet`` (gitignored; produced by
    ``scripts/form8k_fetch.py`` — 25 large-cap issuers, fixed window from
    2026-05-01). Events carry the legally mandated 8-K item list
    (regex-extracted from the primary document, entity-spellings normalized)
    and ONE category via a rare-material-first precedence table. Docs the
    classifier cannot read are counted as ``unclassified`` — never guessed.
    """
    fp = Path("data/cache/form8k_aggregate.parquet")
    if not fp.exists():
        print(
            "[export-terminal] SKIP form8k: data/cache/form8k_aggregate.parquet "
            "not present (tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    df = pd.read_parquet(fp)
    by_cat: dict[str, int] = df["category"].value_counts().to_dict()
    events = []
    # Bounded 50-issuer universe (~2.6k events/yr worst case); the cap is a
    # long-term growth guard, NOT a display slice — by_category/unclassified
    # count the full frame, so a cap hit desyncs counts vs the visible list
    # and the contract test (len(events) == total) fails LOUDLY rather than
    # silently truncating. It fired 2026-11-03..05 at 300 (frame hit 312);
    # maintainer action = raise the bound (600, ~6 months headroom), never
    # silently truncate.
    for _, r in df.head(600).iterrows():
        events.append({
            "ticker": str(r["ticker"]),
            "company": str(r["company"]),
            "filing_date": str(r["filing_date"]),
            "form": str(r["form"]),
            "items": [i for i in str(r["items"]).split(",") if i],
            "category": str(r["category"]),
            "doc_url": str(r["doc_url"]),
        })
    payload = {
        "status": "ok",
        "as_of": str(df["filing_date"].max()),
        "window": {"start": str(df["filing_date"].min()), "end": str(df["filing_date"].max())},
        "issuers": int(df["ticker"].nunique()),
        "total": int(len(df)),
        "unclassified": int(by_cat.get("unclassified", 0)),
        "by_category": {k: int(v) for k, v in sorted(by_cat.items())},
        "events": events,
        "methodology": (
            "SEC Form 8-K current reports — the legally mandated material-event "
            "disclosure (public domain, 17 U.S.C. §105), due within 4 business "
            "days of the event. Panel streams a bounded 50 large-cap issuer "
            "set (5 mega-cap seed + v2 20 + v3 25 across financials, payments, "
            "healthcare, staples, energy, industrials, tech/comm — breadth "
            "expansions 2026-08-22; still bounded, NOT full market; XOM "
            "carries both its pre-succession CIK and the 2026-07-01 8-K12B "
            "successor entity) "
            "since "
            "2026-05-01; each row links the EDGAR primary document. Items are "
            "regex-extracted from the primary doc (nbsp/thin-space entities "
            "normalized) and mapped to ONE category by a rare-material-first "
            "precedence (delisting > merger completion > control change > "
            "non-reliance > officer changes > ... > exhibits); the full item "
            "list is preserved per row. Documents whose items cannot be "
            "extracted are counted as unclassified — never guessed. "
            "Filing-date point-in-time; 8-K/A amendments are new accessions "
            "(immutable). Display-only, not a research claim; NOT part of "
            "any OOS pipeline."
        ),
    }
    (WEB / "form8k.json").write_text(json.dumps(_stamp(payload), indent=2, default=str))
    print(
        f"[export-terminal] form8k: {payload['total']} events, "
        f"as_of {payload['as_of']}, unclassified {payload['unclassified']}",
        flush=True,
    )


def export_form_ipo() -> None:
    """US IPO registration/pricing stream — EDGAR S-1 family + 424B4 (display-only).

    Reads ``data/cache/form_ipo_aggregate.parquet`` (gitignored; produced by
    ``scripts/form_ipo_fetch.py`` — whole-market EFTS form-level queries over a
    fixed ~120-day window). Status is derived from the immutable form type:
    S-1/S-1/A = ``filed`` (registration on file), 424B4 = ``priced`` (statutory
    final prospectus = pricing complete).

    Offer price comes from the BOUNDED second stage
    (``data/cache/form_ipo_price_parsed.json``, produced by
    ``scripts/form_ipo_price_parse.py`` — cover-page parse of the NEWEST ≤80
    priced 424B4 filings only). The cache may be absent or partial: every row
    then carries ``offer_price: null``, never a guess. Only exact-tier parses
    become values (draft/range wording and no-match stay honest nulls — see
    ``aionis.ingest.form_ipo_price``); this exporter re-validates every value
    into a sane envelope before it ships.
    """
    fp = _FORM_IPO_PARQUET
    if not fp.exists():
        print(
            "[export-terminal] SKIP form_ipo: data/cache/form_ipo_aggregate.parquet "
            "not present (tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    from aionis.ingest.form_ipo_price import (
        load_cache_meta,
        load_price_cache,
        merge_offer_prices,
    )

    # On a fresh CI checkout the walk cache (form_ipo_price_cache.json) is
    # absent — the walker never ran here, so the requests ledger is empty and
    # the walk-derived offer prices are missing. The tracked ipo.json (with
    # its last-committed walk data) is more complete; skip rather than
    # overwrite with a degraded panel.
    if not load_cache_meta():
        print(
            "[export-terminal] SKIP form_ipo: walk cache absent on this "
            "machine (walker never ran; tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    df = pd.read_parquet(fp)
    by_status = {
        k: int(v) for k, v in df["status"].value_counts().sort_index().items()
    }
    by_form = {k: int(v) for k, v in df["form"].value_counts().sort_index().items()}
    price_cache = load_price_cache()
    price_meta_src = load_cache_meta()

    filings = []
    # Full window export (every filing visible — the /ipo stream reads newest-
    # first with client-side paging); 1200 is a payload-size safety cap only.
    for _, r in df.head(1200).iterrows():
        filings.append({
            "company": str(r["company"]),
            "ticker": str(r["ticker"]),
            "filed_date": str(r["filed_date"]),
            "form": str(r["form"]),
            "status": str(r["status"]),
            "doc_url": str(r["doc_url"]),
        })
    merge_offer_prices(filings, price_cache)

    # Coverage math over the bounded target set (newest ≤80 priced 424B4) —
    # recomputed here from the SAME stable selection rule the walker uses so
    # the disclosed counts always reconcile with the visible rows.
    TARGET_CAP = 80
    n_priced = by_status.get("priced", 0)
    priced_newest = (
        df[df["status"] == "priced"]
        .sort_values("filed_date", ascending=False, kind="stable")
    )
    target_accs = priced_newest.head(TARGET_CAP)["accession"]
    conf = {"exact": 0, "low": 0, "none": 0}
    attempted = failed = 0
    errors: dict[str, int] = {}
    for acc in target_accs:
        e = price_cache.get(acc)
        if e is None:
            continue  # never walked yet (walk aborted before reaching this row)
        attempted += 1
        if e.get("ok") is False:
            failed += 1
            key = str(e.get("error") or "unknown").split(":")[0]
            errors[key] = errors.get(key, 0) + 1
        elif e.get("confidence") in conf:
            conf[e["confidence"]] += 1
    parsed_exact = sum(1 for f in filings if f.get("offer_price") is not None)
    coverage_pct = round(100.0 * parsed_exact / n_priced, 1) if n_priced else 0.0

    payload = {
        "status": "ok",
        "as_of": str(df["filed_date"].max()),
        "window": {"start": str(df["filed_date"].min()), "end": str(df["filed_date"].max())},
        "issuers": int(df["issuer_cik"].nunique()),
        "total": int(len(df)),
        "by_status": by_status,
        "by_form": by_form,
        # Rows carrying an exact-tier offer price (all other rows null).
        "offer_price_parsed": parsed_exact,
        "offer_price_meta": {
            "target_cap_docs": TARGET_CAP,
            "priced_filings": n_priced,
            "newest_targeted": min(n_priced, TARGET_CAP),
            "attempted": attempted,
            "fetch_failed": failed,
            "fetch_errors": errors,
            "confidence": conf,
            "coverage_pct_of_priced": coverage_pct,
            # Honest request ledger recorded by the bounded walk. When the
            # walker has never run on this machine (fresh CI checkout), the
            # meta is empty and the whole block is honestly null — the
            # tracked ipo.json retains its last-committed value instead.
            "requests": (
                {
                    "task_budget": price_meta_src.get("task_budget_requests", 170),
                    "cumulative_walk": price_meta_src.get("requests_cumulative", 0),
                    "walk_cap": price_meta_src.get("walk_cap_requests"),
                    "last_walk": price_meta_src.get("requests_this_walk", 0),
                }
                if price_meta_src
                else None
            ),
            "target_as_of": (
                # Newest TARGETED filed_date (the same stable selection as the
                # walker) — a DATE, not an accession.
                str(priced_newest.iloc[0]["filed_date"])
                if len(priced_newest) else None
            ),
        },
        "filings": filings,
        "methodology": (
            "US IPO registration/pricing stream — SEC EDGAR EFTS whole-market "
            "form-level queries (public domain, 17 U.S.C. §105), fixed ~120-day "
            "window, filed-date point-in-time, one row per accession (an S-1/A "
            "amendment is a new filing, never a silent overwrite). Status is "
            "derived from the immutable form type: S-1 / S-1/A = filed "
            "(registration statement on file); 424B4 = priced (the statutory "
            "final prospectus under Securities Act Rule 424(b)(4) is filed "
            "after pricing — its appearance marks a priced offering). Offer "
            "price is a BOUNDED second-stage extraction, not full coverage: "
            "only the newest ≤80 priced (424B4) filings are walked politely "
            "(≥2.1 s spacing, hard request budget disclosed in "
            "offer_price_meta.requests), their EDGAR index + primary document "
            "fetched, and the cover page regex-parsed with graded confidence — "
            "EXACT (single final printed price → exported), LOW (draft/range "
            "wording near the label → value withheld, counted, never guessed) "
            "and NO-MATCH; every unparsed row stays offer_price=null with its "
            "EDGAR index link. Share count, proceeds, and expected listing "
            "date are NOT extracted at any tier. Honest scope disclosures: "
            "(2) the 424B4 form-level catch includes priced follow-on "
            "offerings by already-listed issuers (e.g. S-3 shelf takedowns), "
            "not only first-day IPOs — this panel is the registration/pricing "
            "STREAM, not a curated IPO list; (3) no company-level state "
            "machine is applied (rows are filing-level). Ticker is parsed from "
            "the EDGAR display name where present; pre-symbol S-1 filers carry "
            "none (empty, never guessed). Counts are FILING counts, not "
            "company counts. Display-only, exploratory, not a research claim; "
            "NOT part of any OOS pipeline."
        ),
    }
    (WEB / "ipo.json").write_text(json.dumps(_stamp(payload), indent=2, default=str))
    print(
        f"[export-terminal] form_ipo: {payload['total']} filings "
        f"({payload['by_status']}), {payload['issuers']} issuers, "
        f"offer_price {parsed_exact}/{n_priced} priced ({coverage_pct}%), "
        f"as_of {payload['as_of']}",
        flush=True,
    )


def export_form_d() -> None:
    """US Form D exempt-offering stream — the primary-market (一级市场) panel.

    Reads ``data/cache/form_d_aggregate.parquet`` (gitignored; produced by
    ``scripts/form_d_fetch.py`` — whole-market EFTS form-level query,
    ``forms=D`` expands to D + D/A, fixed ~90-day window). Status from the
    immutable form type: D = ``new`` (a new exempt-offering notice),
    D/A = ``amendment`` (new accession). The offering amount / sold amount /
    industry live inside the filing's primary XML and are NOT parsed (honest
    v1 limit, disclosed — resolving one primary doc per filing would cost
    ~4,300 extra requests for the window). Filers are private companies by
    definition: ``ticker`` is almost always empty (honest, never guessed).
    """
    fp = Path("data/cache/form_d_aggregate.parquet")
    if not fp.exists():
        print(
            "[export-terminal] SKIP form_d: data/cache/form_d_aggregate.parquet "
            "not present (tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    df = pd.read_parquet(fp)
    if df.empty:
        print(
            "[export-terminal] SKIP form_d: empty parquet (tracked JSON "
            "retains last-committed value)",
            flush=True,
        )
        return
    by_form = {k: int(v) for k, v in df["form"].value_counts().sort_index().items()}
    # ~145 notices/day → ~4,300/window; visible rows capped for payload size
    # (the stream reads newest-first with client-side paging).
    filings = []
    for _, r in df.head(600).iterrows():
        filings.append({
            "company": str(r["company"]),
            "ticker": str(r["ticker"]),
            "filed_date": str(r["filed_date"]),
            "form": str(r["form"]),
            "status": str(r["status"]),
            "doc_url": str(r["doc_url"]),
        })
    payload = {
        "status": "ok",
        "as_of": str(df["filed_date"].max()),
        "window": {"start": str(df["filed_date"].min()), "end": str(df["filed_date"].max())},
        "issuers": int(df["issuer_cik"].nunique()),
        "total": int(len(df)),
        "by_form": by_form,
        "filings": filings,
        "methodology": (
            "US Form D exempt-offering notices (一级市场) — SEC EDGAR EFTS "
            "whole-market form-level queries (public domain, 17 U.S.C. §105), "
            "fixed ~90-day window, filed-date point-in-time, one row per "
            "accession (a D/A amendment is a new filing, never a silent "
            "overwrite). forms=D expands to D + D/A (live-probed 2026-08-23; "
            "volume ~145 notices/day). Status from the immutable form type: "
            "D = new exempt-offering notice; D/A = amendment. Honest v1 "
            "limits, disclosed not papered over: (1) the offering amount, "
            "amount sold, industry, and related persons live INSIDE the "
            "filing's primary XML document and are not extracted here — each "
            "row links the filing's EDGAR index page, which lists every "
            "document; (2) Form D filers are typically private companies, so "
            "the ticker column is almost always empty (the EDGAR display "
            "name carries none) — honest, never guessed; (3) Form D covers "
            "Regulation D and other exemptions, including hedge-fund and "
            "fund notices — this panel is the exempt-offering STREAM, not a "
            "curated venture-round list; (4) EFTS serves at most 10,000 hits "
            "per query — the first 90-day probe (2026-08-23) hit the cap and "
            "received only the newest 41 days, so the fetch now queries a "
            "rolling 30-day window (~7,300 filings, under the cap) and the "
            "aggregate ACCUMULATES across runs (dedup by accession; the "
            "panel's window spans everything ever fetched). Visible rows "
            "capped at 600 newest for payload size (total/by_form count the "
            "full aggregate). Display-only, exploratory, NOT a research "
            "claim."
        ),
    }
    (WEB / "form_d.json").write_text(json.dumps(_stamp(payload), indent=2, default=str))
    print(
        f"[export-terminal] form_d: {payload['total']} filings "
        f"({payload['by_form']}), {payload['issuers']} issuers, "
        f"as_of {payload['as_of']}",
        flush=True,
    )


def export_form_def14a() -> None:
    """US DEF 14A proxy-statement stream — the governance panel on /executives.

    Reads ``data/cache/form_def14a_aggregate.parquet`` (gitignored; produced
    by ``scripts/def14a_fetch.py`` — whole-market EFTS form-level query,
    ``forms=DEF%2014A``; live probe 2026-08-23: 1,387 filings / 120-day
    window, all carrying form ``DEF 14A`` — proxy amendments are filed as
    DEFA14A, a separate root form out of v1 scope). Status from the immutable
    form type: DEF 14A = ``new``; DEF 14A/A = ``amendment`` (defense-in-depth
    arm — no such row exists today). The directors/executives, compensation,
    and ownership tables live INSIDE the proxy statement's primary HTML and
    are NOT parsed (honest v1 limit, disclosed — person-level parsing is
    deferred; resolving one primary document per filing would cost ~1,400
    extra requests for the window). Filers are public companies: ~75% of
    rows carry a ticker parsed from the EDGAR display name (honest, never
    guessed when absent)."""
    fp = Path("data/cache/form_def14a_aggregate.parquet")
    if not fp.exists():
        print(
            "[export-terminal] SKIP form_def14a: data/cache/form_def14a_aggregate.parquet "
            "not present (tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    df = pd.read_parquet(fp)
    if df.empty:
        print(
            "[export-terminal] SKIP form_def14a: empty parquet (tracked JSON "
            "retains last-committed value)",
            flush=True,
        )
        return
    by_form = {k: int(v) for k, v in df["form"].value_counts().sort_index().items()}
    # ~12 filings/day off-season; visible rows capped for payload size (the
    # stream reads newest-first with client-side paging).
    filings = []
    for _, r in df.head(600).iterrows():
        filings.append({
            "company": str(r["company"]),
            "ticker": str(r["ticker"]),
            "filed_date": str(r["filed_date"]),
            "form": str(r["form"]),
            "status": str(r["status"]),
            "doc_url": str(r["doc_url"]),
        })
    payload = {
        "status": "ok",
        "as_of": str(df["filed_date"].max()),
        "window": {"start": str(df["filed_date"].min()), "end": str(df["filed_date"].max())},
        "issuers": int(df["issuer_cik"].nunique()),
        "total": int(len(df)),
        "by_form": by_form,
        "filings": filings,
        "methodology": (
            "US DEF 14A definitive proxy statements (代理委托书 — the "
            "board/executive governance stream) — SEC EDGAR EFTS whole-market "
            "form-level queries (public domain, 17 U.S.C. §105), fixed ~120-day "
            "window, filed-date point-in-time, one row per accession (an "
            "amendment would be a new filing, never a silent overwrite). "
            "forms=DEF%2014A (live-probed 2026-08-23: 1,387 filings, every "
            "row form DEF 14A; proxy amendments are in practice filed as "
            "DEFA14A additional materials — a separate root form outside this "
            "panel's scope, and the DEF 14A/A -> amendment arm is kept as "
            "defense-in-depth). Status from the immutable form type: "
            "DEF 14A = new definitive proxy statement. Honest v1 limits, "
            "disclosed not papered over: (1) director/executive names, "
            "compensation, and beneficial ownership live INSIDE the proxy "
            "statement's primary HTML document and are not parsed — person-"
            "level extraction is deferred (each filing is thousands of lines "
            "of HTML; resolving + parsing one per filing would cost ~1,400 "
            "extra requests for the window); the amounts are not extracted "
            "either — each row links the filing's EDGAR index page, which "
            "lists every document; (2) the ticker is parsed from the EDGAR "
            "display name and is empty for ~25% of filers (honest, never "
            "guessed); (3) DEF 14A volume is strongly seasonal (Jan-Apr "
            "proxy season), so the growing fixed-anchor window will "
            "eventually approach EFTS's 10,000-hit cap — the fetch splits "
            "adaptively near it (not triggered at the 2026-08-23 probe). "
            "Visible rows capped at 600 newest for payload size (total/by_form "
            "count the full aggregate). Display-only, exploratory, NOT a "
            "research claim."
        ),
    }
    (WEB / "def14a.json").write_text(json.dumps(_stamp(payload), indent=2, default=str))
    print(
        f"[export-terminal] form_def14a: {payload['total']} filings "
        f"({payload['by_form']}), {payload['issuers']} issuers, "
        f"as_of {payload['as_of']}",
        flush=True,
    )


def export_def14a_persons() -> None:
    """DEF 14A person-level panel — directors / executive officers.

    Reads ``data/cache/def14a_persons_parsed.json`` (gitignored; produced by
    ``scripts/def14a_persons_fetch.py`` via ``aionis.ingest.def14a_persons``
    — the BOUNDED v2 lane over the newest ~150 panel filings: one
    filing-index GET + one primary-doc GET per filing, idempotent per-
    accession caches, hard 45-minute wall-clock budget). Names/roles come
    from conservative tiered parsing ONLY (age-anchored roster rows or
    middle-initial names with a witnessed role word); a document the parser
    cannot read yields persons=[] and parsed=false — an honest null, never a
    guessed name (宁可 null 不猜测). Coverage is reported as-counted over the
    processed prefix; the top-persons "board-seat intersection" keys on
    normalized full names (same-name merges may join namesakes — disclosed,
    display-only). Cache rows parsed by the PRE-fix parser (the parse cache
    predates the structural-age-tail fix) are cleansed at assembly via
    ``cleanse_cached_person_rows`` — provably structural bare "Age" tails are
    stripped / re-merged before any row enters the panel."""
    from aionis.ingest.def14a_persons import (
        ROLE_ORDER,
        _norm_name,
        cleanse_cached_person_rows,
    )

    fp = Path("data/cache/def14a_persons_parsed.json")
    if not fp.exists():
        print(
            "[export-terminal] SKIP def14a_persons: data/cache/def14a_persons_parsed.json "
            "not present (tracked JSON retains last-committed value)",
            flush=True,
        )
        return
    parsed = json.loads(fp.read_text(encoding="utf-8"))
    results: dict = parsed.get("results", {})
    if not results:
        print(
            "[export-terminal] SKIP def14a_persons: empty parse cache "
            "(tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    n_processed = len(results)
    n_with = sum(1 for r in results.values() if r.get("parsed"))
    # TASK-DISP-X: stale PRE-fix cache rows (bare "Age" tails) are cleansed
    # before assembly; the panel-wide name keys give every filing — including
    # filings whose roster rows are ALL dirty — the same clean-twin witness.
    panel_keys = {
        _norm_name(str(p.get("name") or ""))
        for r in results.values()
        if r.get("parsed")
        for p in (r.get("persons") or [])
    }
    boards: list[dict] = []
    # name-key -> {roles union, seats: [(company, roles-at-that-company)]}
    persons: dict[str, dict] = {}
    for _accession, rec in results.items():
        ps = rec.get("persons") or []
        if not (rec.get("parsed") and ps):
            continue
        ps = cleanse_cached_person_rows(ps, known_name_keys=panel_keys)
        n_directors = sum(1 for p in ps if p["roles"] and set(p["roles"]) & {"director", "chairman"})
        n_officers = sum(1 for p in ps if p["roles"] and set(p["roles"]) - {"director", "chairman"})
        boards.append({
            "company": str(rec.get("company", "")),
            "ticker": str(rec.get("ticker", "")),
            "issuer_cik": str(rec.get("issuer_cik", "")),
            "n_persons": len(ps),
            "n_directors": n_directors,
            "n_officers": n_officers,
            "filed_date": str(rec.get("filed_date", "")),
            "doc_url": str(rec.get("doc_url", "")),
        })
        company = str(rec.get("company", ""))
        for p in ps:
            key = _norm_name(p["name"])
            entry = persons.setdefault(
                key, {"name": p["name"], "roles": [], "seats": []},
            )
            entry["roles"] = [r for r in ROLE_ORDER if r in set(entry["roles"]) | set(p["roles"])]
            entry["seats"].append({"company": company, "roles": list(p["roles"])})

    # n_companies/n_director_seats are seat-count facts (per-company role
    # lists kept so a directorship is distinguishable from an officership).
    top_persons = sorted(
        persons.values(), key=lambda e: (-len(e["seats"]), e["name"]),
    )[:50]
    top_out = [{
        "name": e["name"],
        "roles": e["roles"],
        "n_companies": len(e["seats"]),
        "n_director_seats": sum(
            1 for s in e["seats"] if set(s["roles"]) & {"director", "chairman"}
        ),
        "companies": [s["company"] for s in e["seats"]][:10],
    } for e in top_persons]

    by_role = {
        role: sum(1 for e in persons.values() if role in e["roles"])
        for role in ROLE_ORDER
    }
    by_role = {k: v for k, v in by_role.items() if v}
    confidence = {
        "section_age_rows": sum(
            1 for r in results.values() if r.get("method") == "section_age_rows"
        ),
        "section_name_roles": sum(
            1 for r in results.values() if r.get("method") == "section_name_roles"
        ),
        "unparsed_no_persons": sum(
            1 for r in results.values()
            if not r.get("parsed") and not r.get("error")
        ),
        "fetch_or_doc_errors": sum(1 for r in results.values() if r.get("error")),
    }
    # Persons desc, then newest filed_date first (two stable passes).
    boards.sort(key=lambda b: b["filed_date"], reverse=True)
    boards.sort(key=lambda b: -b["n_persons"])
    filed_dates = [str(r.get("filed_date", "")) for r in results.values() if r.get("filed_date")]
    payload = {
        "status": "ok",
        "as_of": max(filed_dates) if filed_dates else None,
        "n_filings_target": int(parsed.get("n_target", 0)),
        "n_filings_processed": n_processed,
        "n_with_persons": n_with,
        "coverage_pct": round(100.0 * n_with / n_processed, 1) if n_processed else 0.0,
        "n_persons_distinct": len(persons),
        "by_role": by_role,
        "confidence": confidence,
        "boards": boards,
        "top_persons": top_out,
        "request_accounting": {
            "n_http_requests_last_fetch": int(parsed.get("n_requests", 0)),
            "budget_seconds": int(parsed.get("budget_seconds", 0)),
            "budget_hit": bool(parsed.get("budget_hit", False)),
            "fetched_at": parsed.get("fetched_at", ""),
        },
        "methodology": (
            "DEF 14A person-level panel (董事/高管人级档案) over the NEWEST "
            f"{int(parsed.get('n_target', 0))} proxy filings of the /executives "
            "DEF 14A stream — a bounded lane: each filing's primary document "
            "resolved from its EDGAR filing index (<= 2 GETs per filing, "
            "idempotent per-accession caches, >= 2.1s spacing, hard 45-minute "
            "wall-clock budget; the last fetch spent "
            f"{int(parsed.get('n_requests', 0))} HTTP requests and "
            f"{'HIT' if parsed.get('budget_hit') else 'did not hit'} the "
            "budget). Parsing is CONSERVATIVE and TIERED: (1) section_age_rows "
            "(HIGH) — the classic 'Name (Age) Title Since' roster row in any "
            "spelling, a 2-4 token capitalized name with a standalone age "
            "bounded 30-99 and a role word witnessed on the same row, also "
            "reconstructed from word-fragmented inline-XBRL layouts by "
            "anchor-delimiting the joined stream; (2) section_name_roles "
            "(MEDIUM) — 'First M. Last' (middle-initial) + a role word inside "
            "a located directors/executives section. Everything else yields "
            "persons=[] and parsed=false — an honest NULL, never a guessed "
            "name (宁可 null 不猜测); coverage below counts only what was "
            f"processed ({n_with}/{n_processed} filings with persons = "
            f"{round(100.0 * n_with / n_processed, 1) if n_processed else 0.0}%"
            "), never an extrapolation. Roles are canonical role WORDS "
            "witnessed near the person's row or bio — they may include past "
            "or external-company titles (e.g. a director who is CEO of "
            "another firm), displayed as text-witnessed hints not employment "
            "records; boards-card director/officer counts are independent "
            "sets (a CEO-director counts in both). Distinct-person identity "
            "keys on the normalized full name across filings — same-name "
            "merges may join namesakes and hyphenated/apostrophe/initials-"
            "first names (JW Roth) are conservatively MISSED, both disclosed. "
            "Display-only, exploratory, NOT a research claim."
        ),
    }
    (WEB / "def14a_persons.json").write_text(json.dumps(_stamp(payload), indent=2, default=str))
    print(
        f"[export-terminal] def14a_persons: {n_with}/{n_processed} filings with "
        f"persons ({payload['coverage_pct']}%), {len(persons)} distinct persons, "
        f"{len(boards)} boards, as_of {payload['as_of']}",
        flush=True,
    )


def export_filing_stream() -> None:
    """Unified cross-form SEC filing stream v2 (display-only, DIRECT).

    Reads ``data/cache/filing_stream_aggregate.parquet`` (gitignored; produced
    by ``scripts/filing_stream_fetch.py`` via ``aionis.ingest.filing_stream``
    — DIRECT whole-market EFTS queries, one root form at a time: 8-K / 10-K /
    10-Q / S-1 family / 4 / D / DEF 14A / DEFA14A / 424B4, each expanding to
    its /A amendments; SC 13D /
    SC 13G via the daily crawler index lanes because EFTS froze on Schedule
    13 after 2024-12-17). v1 (2026-08-23) DERIVED this feed by merging the
    terminal's six committed panels — coverage was bounded by each panel's
    visible cap and 10-K/10-Q were absent; v2 is the source query itself, so
    the by_form counts are the EDGAR window, not inherited panel caps.
    13F-HR stays excluded (quarterly manager filings, not company events —
    the /filers registry carries them). Form-family completion (2026-08-23):
    DEF 14A + DEFA14A (additional proxy soliciting material, a SEPARATE root
    form — proxy amendments in practice, not DEF 14A/A) and 424B4 (IPO
    pricing prospectus) joined the stream; the /executives panel keeps its
    own DEF 14A deep-dive lane.
    Visible cap 800 newest, unchanged from v1; the 10-K/10-Q families
    additionally ride dedicated deep-cut lists (cap 400 each) because the
    800-newest cap squeezes periodic-report depth in filing season.
    """
    fp = Path("data/cache/filing_stream_aggregate.parquet")
    if not fp.exists():
        print(
            "[export-terminal] SKIP filing_stream: data/cache/"
            "filing_stream_aggregate.parquet not present (tracked JSON "
            "retains last-committed value)",
            flush=True,
        )
        return
    df = pd.read_parquet(fp)
    if df.empty:
        print(
            "[export-terminal] SKIP filing_stream: empty parquet (tracked "
            "JSON retains last-committed value)",
            flush=True,
        )
        return
    stats: dict = {}
    stats_fp = Path("data/cache/filing_stream_stats.json")
    if stats_fp.exists():
        try:
            stats = json.loads(stats_fp.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            stats = {}

    rows: list[dict] = []
    for _, r in df.iterrows():
        who = str(r.get("who", "")).strip()
        url = str(r.get("doc_url", ""))
        d = str(r.get("filed_date", ""))
        if url.startswith("http://www.sec.gov"):
            url = "https" + url[len("http"):]
        ticker = str(r.get("ticker", ""))
        # v1 add() hygiene, re-applied defense-in-depth: a row needs a
        # subject, a date and an EDGAR link; tickers never leak str(None).
        if not (d and url.startswith("https://www.sec.gov/") and who and who != "—"):
            continue
        rows.append({
            "form": str(r.get("form", "")),
            "who": who,
            "ticker": ticker if ticker not in ("", "None", "nan") else "",
            "filed_date": d,
            "doc_url": url,
        })
    if not rows:
        print(
            "[export-terminal] SKIP filing_stream: 0 usable rows in parquet "
            "(tracked JSON retains last-committed value)",
            flush=True,
        )
        return
    rows.sort(key=lambda r: (r["filed_date"], r["form"]), reverse=True)
    visible = rows[:800]
    by_form: dict[str, int] = {}
    for r in visible:
        by_form[r["form"]] = by_form.get(r["form"], 0) + 1

    # Form-family deep cuts (the /annual + /quarterly routes): the 800-newest
    # visible cap squeezes 10-K/10-Q depth — filing season packs thousands of
    # 10-Qs beyond the newest days, so the visible stream can carry ZERO
    # periodic-report rows while total_merged counts them. Each family gets its
    # own newest-first slice from the SAME direct-query parquet (rows, not
    # visible), its own cap 400, and a FULL-window count (*_total) so the KPI
    # shows the window, not the payload cap.
    annual_forms = ("10-K", "10-K/A")
    quarterly_forms = ("10-Q", "10-Q/A")
    annual_filings = [r for r in rows if r["form"] in annual_forms][:400]
    quarterly_filings = [r for r in rows if r["form"] in quarterly_forms][:400]
    annual_total = sum(1 for r in rows if r["form"] in annual_forms)
    quarterly_total = sum(1 for r in rows if r["form"] in quarterly_forms)

    # Per-form request accounting from the fetcher's stats sidecar (the
    # honest ledger: declared window totals + page requests per root form).
    forms_stats = stats.get("forms", {}) if isinstance(stats, dict) else {}
    daily_lane = (
        stats.get("schedule13_daily_lane_rows")
        if isinstance(stats, dict)
        else None
    )
    accounting: list[str] = []
    for root, fs in forms_stats.items():
        reqs = sum(w.get("requests", 0) for w in fs.get("windows", []))
        tot = sum(w.get("total", 0) for w in fs.get("windows", []))
        note = ""
        if fs.get("split"):
            note = " (split into 2 half-windows at the 7-day midpoint)"
        elif fs.get("capped_kept"):
            note = " (capped at floor — newest-first 10k kept, disclosed)"
        if root == "SC 13D" and daily_lane is not None:
            note += (
                f"; EFTS frozen on Schedule 13 — shared SC 13D+13G daily-index "
                f"lane {daily_lane:,} rows"
            )
        elif root == "SC 13G":
            note += "; EFTS frozen (probed 0, same shared daily lane)"
        accounting.append(f"{root}: {tot:,} declared / {reqs} page requests{note}")
    accounting_txt = "; ".join(accounting) if accounting else "n/a (stats sidecar absent)"
    total_requests = sum(
        w.get("requests", 0) for fs in forms_stats.values() for w in fs.get("windows", [])
    )

    payload = {
        "status": "ok",
        "as_of": visible[0]["filed_date"],
        # The FULL aggregate's span (the trailing ~14-day query window) —
        # the 800 newest visible rows may all sit on the last dissemination
        # day, which would misrepresent the window as one day.
        "window": {
            "start": min(r["filed_date"] for r in rows),
            "end": max(r["filed_date"] for r in rows),
        },
        "total_merged": len(rows),
        "n_visible": len(visible),
        "by_form": dict(sorted(by_form.items(), key=lambda kv: -kv[1])),
        "filings": visible,
        "annual_filings": annual_filings,
        "quarterly_filings": quarterly_filings,
        "annual_total": annual_total,
        "quarterly_total": quarterly_total,
        "methodology": (
            "Unified cross-form SEC filing stream v2 — DIRECT EDGAR queries "
            "(public domain, 17 U.S.C. §105; filed-date PIT), one root form "
            "per EFTS query (never a comma list — efts mis-parses root+/A "
            "families): 8-K / 10-K / 10-Q / S-1 family / 4 / D / DEF 14A / "
            "DEFA14A / 424B4, each expanding to its /A amendments. v1→v2 "
            "migration: v1 (2026-08-23) "
            "derived this feed by merging six committed panels — coverage was "
            "bounded by each panel's visible cap (its window spanned only the "
            "panels' newest days) and 10-K/10-Q were absent; v2 IS the source "
            "query over a trailing 14-day window, so by_form counts the "
            "EDGAR window. Form-family completion (2026-08-23): DEF 14A "
            "(definitive proxy, space %20-encoded in the EFTS query) and "
            "DEFA14A (additional proxy soliciting material — a SEPARATE root "
            "form, the proxy-amendment vehicle in practice) joined the "
            "stream alongside 424B4 (the IPO pricing prospectus); measured "
            "window volumes 80 / 166 / 21, all far under the split threshold. "
            "Request accounting (declared totals / EFTS pages, "
            f"{total_requests} pages total): {accounting_txt}. Form 4 is "
            "split into two ~7-day half-windows unconditionally (busiest "
            "family — 10-15k/14d in filing season would exceed EFTS's "
            "10,000-hit cap); every other form splits adaptively when a "
            "declared window total reaches 9,500. SC 13D / SC 13G: EFTS froze "
            "on the Schedule 13 family after 2024-12-17 (machine-verified "
            "zero on each run), so those rows come from the EDGAR daily "
            "crawler index lanes (the same dissemination feed as the "
            "smart_money / stakes_13g panels), subject resolved offline by "
            "ticker. Honest limits: (1) 13F-HR is excluded (quarterly "
            "manager holdings, not company events — carried by the /filers "
            "registry); (2) DEF 14A / DEFA14A ride the stream as index-page "
            "rows — the /executives panel keeps its own DEF 14A deep-dive "
            "lane (person-level proxy parsing stays DEFERRED there); "
            "(3) Form 4 'who' is the reporting person (the first "
            "display_names entry), with the issuer carried as the ticker "
            "label from the CURRENT SEC company_tickers snapshot — a "
            "display label, never a research input; (4) the 800-newest "
            "visible cap is a payload-size cap (total_merged counts the full "
            "window); (5) the 10-K and 10-Q families each carry an OWN "
            "deep-cut list (annual_filings / quarterly_filings, newest-first, "
            "cap 400 each) sliced from the same parquet, with full-window "
            "counts in annual_total / quarterly_total. Display-only, "
            "exploratory, NOT a research claim."
        ),
    }
    (WEB / "filing_stream.json").write_text(
        json.dumps(_stamp(payload), indent=2, default=str)
    )
    print(
        f"[export-terminal] filing_stream: {len(visible)} visible of "
        f"{len(rows)} direct-query rows across {len(by_form)} forms, "
        f"as_of {payload['as_of']}; deep cuts 10-K {len(annual_filings)}/"
        f"{annual_total}, 10-Q {len(quarterly_filings)}/{quarterly_total}",
        flush=True,
    )


def export_form13f_dir() -> None:
    """13F filer DIRECTORY — every CIK that filed 13F-HR(/A) in ~a year.

    Reads ``data/cache/form13f_dir.parquet`` (gitignored; produced by
    ``scripts/form13f_dir_fetch.py`` via ``aionis.ingest.form13f_dir`` —
    EFTS form-level queries over trailing calendar quarters, adaptively
    split when a window nears the 10,000-hit cap; ``browse-edgar`` cannot
    enumerate a form type without a company, verified 2026-08-23). Directory
    FACTS only (name / CIK / filing+amendment counts / latest filed) — the
    holdings books stay in form13f; each row links the filer's EDGAR 13F
    history. Full list exported (the payload rides a DEDICATED web module,
    the form13f.ts precedent — never the shared barrel).
    """
    fp = Path("data/cache/form13f_dir.parquet")
    if not fp.exists():
        print(
            "[export-terminal] SKIP form13f_dir: data/cache/form13f_dir.parquet "
            "not present (tracked JSON retains last-committed value)",
            flush=True,
        )
        return
    df = pd.read_parquet(fp)
    if df.empty:
        print(
            "[export-terminal] SKIP form13f_dir: empty parquet (tracked "
            "JSON retains last-committed value)",
            flush=True,
        )
        return
    filers = [
        {
            "cik": str(int(r["cik"])).zfill(10),
            "name": str(r["name"]),
            "n_filings": int(r["n_filings"]),
            "n_amendments": int(r["n_amendments"]),
            "latest_filed": str(r["latest_filed"]),
        }
        for _, r in df.iterrows()
    ]
    payload = {
        "status": "ok",
        "as_of": str(df["latest_filed"].max()),
        "window": {
            "start": str(df["latest_filed"].min()),
            "end": str(df["latest_filed"].max()),
        },
        "n_filers": int(len(df)),
        "n_with_amendments": int((df["n_amendments"] > 0).sum()),
        "total_filings": int(df["n_filings"].sum() + df["n_amendments"].sum()),
        "filers": filers,
        "methodology": (
            "13F filer directory — every CIK that filed a 13F-HR or 13F-HR/A "
            "over the trailing annual cycle of calendar quarters (2025-09 "
            "through today), aggregated from EDGAR EFTS form-level queries "
            "(public domain, 17 U.S.C. §105; filed-date PIT). browse-edgar "
            "cannot enumerate a form type without a company (verified "
            "2026-08-23), so the directory rides the same EFTS machinery as "
            "the IPO/Form D streams, with quarter windows ADAPTIVELY SPLIT "
            "when a declared total nears EFTS's 10,000-hit cap (Q2-2026 "
            "observed at 9,625). Per-CIK facts only: name, filing and "
            "amendment counts (deduplicated by accession), latest filed "
            "date, and a link to the filer's EDGAR 13F history — holdings "
            "books stay in the form13f panel. 13F-NT notices are not "
            "queried (a no-holdings report is not a holdings filer row; "
            "13F-NT filers that also filed an HR appear via their HR). "
            "Sorted latest-filed first. Display-only, exploratory, NOT a "
            "research claim."
        ),
    }
    (WEB / "filers13f.json").write_text(
        json.dumps(_stamp(payload), indent=2, default=str)
    )
    print(
        f"[export-terminal] form13f_dir: {payload['n_filers']} filers, "
        f"{payload['total_filings']} filings, "
        f"{payload['n_with_amendments']} with amendments, "
        f"as_of {payload['as_of']}",
        flush=True,
    )


def export_korea_proxy() -> None:
    """Korea risk-appetite proxy — USD/KRW (FRED DEXKOUS), display-only.

    The DEGRADED option-C equivalent for the Korean retail-leverage
    dimension: every free first-party margin route is hard-blocked and
    KRX's only official channel is a paid marketplace (six-route evidence
    chain in archive/krx-probes/README.md). The won's dollar rate is a
    Korean risk-appetite/stress proxy (sharp won weakness tracks
    capital-flight and forced-margin-unwind episodes) — the panel states
    IN PLAIN WORDS that this is NOT margin financing; real 신용융자 data
    awaits owner option A (purchase) or B (Korean network exit).
    """
    fp = Path("data/cache/korea_proxy_usdkrw.json")
    if not fp.exists():
        print(
            "[export-terminal] SKIP korea_proxy: data/cache/"
            "korea_proxy_usdkrw.json not present (tracked JSON retains "
            "last-committed value)",
            flush=True,
        )
        return
    obs = json.loads(fp.read_text(encoding="utf-8"))["observations"]
    if not obs:
        print(
            "[export-terminal] SKIP korea_proxy: empty cache (tracked JSON "
            "retains last-committed value)",
            flush=True,
        )
        return
    latest_date, latest = obs[-1]["date"], obs[-1]["value"]
    window_52 = obs[-52:]
    hi = max(o["value"] for o in window_52)
    lo = min(o["value"] for o in window_52)
    w4 = obs[-5]["value"] if len(obs) >= 5 else latest
    series = [{"date": o["date"], "rate": o["value"]} for o in obs[-104:]]
    payload = {
        "status": "ok",
        "as_of": latest_date,
        "series_id": "DEXKOUS",
        "title": "Korean Won to U.S. Dollar Exchange Rate (USD/KRW)",
        "latest_rate": latest,
        "chg_4w_pct": round((latest / w4 - 1) * 100, 2),
        "high_52w": hi,
        "low_52w": lo,
        # 0 = at the 52w low (calm), 100 = at the 52w high (stress).
        "stress_pct_52w": round((latest - lo) / (hi - lo) * 100, 1) if hi > lo else 50.0,
        "series_104w": series,
        "methodology": (
            "Korea risk-appetite PROXY — the won's dollar rate (FRED "
            "DEXKOUS, weekly, Board of Governors, public domain). This is "
            "the owner-approved option-C degraded equivalent for the Korean "
            "retail-leverage dimension: it is NOT margin financing "
            "(신용융자). Every free first-party margin route was verified "
            "blocked (KRX old portal session-enforcement x4, FRED carries no "
            "such series, BOK ECOS TLS-blocked) and KRX's only official "
            "channel is a PAID marketplace — the six-route evidence chain "
            "and resume guide live in archive/krx-probes/README.md. Reading: "
            "a sharp won WEAKNESS (rate up) tracks capital-flight and "
            "forced-margin-unwind episodes, so the 52-week stress position "
            "is a coarse risk-appetite gauge. Real 신용융자 balances will "
            "replace this panel when the owner exercises option A (data "
            "purchase) or B (Korean network exit). Display-only, "
            "exploratory, NOT a research claim."
        ),
    }
    (WEB / "korea_proxy.json").write_text(
        json.dumps(_stamp(payload), indent=2, default=str)
    )
    print(
        f"[export-terminal] korea_proxy: USD/KRW {latest} @ {latest_date} "
        f"(4w {payload['chg_4w_pct']:+.2f}%, 52w stress position "
        f"{payload['stress_pct_52w']}%)",
        flush=True,
    )


def export_politician_trades() -> None:
    """STOCK Act congressional trading — House PTR filing stream (display-only).

    Reads ``data/cache/politician_trades_aggregate.parquet`` (gitignored;
    produced by ``scripts/politician_trades_fetch.py`` — House Clerk PTR
    index, filing-stream level: member / office / filing type / year / PDF
    link). Transaction detail (assets, amounts, dates) lives inside the
    source PDFs and is NOT parsed; late-filing days cannot be computed at
    list level. Senate eFD is Akamai-blocked and disclosed as such.
    """
    fp = Path("data/cache/politician_trades_aggregate.parquet")
    if not fp.exists():
        print(
            "[export-terminal] SKIP politician_trades: data/cache/"
            "politician_trades_aggregate.parquet not present (tracked JSON "
            "retains last-committed value)",
            flush=True,
        )
        return

    df = pd.read_parquet(fp)

    # Party join (house.gov current-member directory): office match + LAST-NAME
    # corroboration — candidates/former members whose StateDst names a district
    # they do not hold stay null (never attributed the incumbent's party).
    from aionis.ingest.politician_trades import join_party

    directory_fp = Path("data/cache/house_directory.parquet")
    parties: list[str | None] = [None] * len(df)
    if directory_fp.exists():
        parties = join_party(df, pd.read_parquet(directory_fp))
    df["party"] = parties
    n_party = int(df["party"].notna().sum())

    filings = []
    # Full filing-stream export (visible == total; 874 filings in the current
    # window) — the /congress view pages client-side. 1000 is a payload-size
    # safety cap, not a display truncation.
    for _, r in df.head(1000).iterrows():
        filings.append({
            "member": str(r["member"]),
            "office": str(r["office"]),
            "filing_type": str(r["filing_type"]),
            "filing_date": str(r["filing_date"]) if pd.notna(r["filing_date"]) else None,
            "filing_year": int(r["filing_year"]),
            "party": r["party"] if pd.notna(r["party"]) else None,
            "doc_url": str(r["doc_url"]),
        })
    top_members = [
        {"member": str(m), "office": str(o), "count": int(c)}
        for (m, o), c in df.groupby(["member", "office"]).size()
        .sort_values(ascending=False)
        .head(12)
        .items()
    ]
    by_year = {str(y): int(n) for y, n in df["filing_year"].value_counts().sort_index().items()}
    payload = {
        "status": "ok",
        # Real filed dates from the bulk FD.xml index (M/D/YYYY as filed,
        # normalized); null only if the index carried none.
        "as_of": str(df["filing_date"].dropna().max()) if df["filing_date"].notna().any() else None,
        "latest_filing_year": int(df["filing_year"].max()),
        "window_years": sorted(int(y) for y in df["filing_year"].unique()),
        "house": {
            "total": int(len(df)),
            "members": int(df["member"].nunique()),
            "filings": filings,
            "by_year": by_year,
            "top_members": top_members,
            "party_coverage": f"{n_party}/{len(df)}",
        },
        "senate": {
            "status": "blocked",
            "note": "efdsearch.senate.gov serves Akamai 'Access Denied' to plain GET — no first-party access; disclosed rather than routed through third parties.",
        },
        "methodology": (
            "STOCK Act congressional trading, v1 = U.S. House Clerk PTR "
            "(Periodic Transaction Report) FILING-STREAM index — public "
            "domain. Source: the Clerk's daily bulk index "
            "(financial-pdfs/{year}FD.zip -> FD.xml), one polite request per "
            "year; FilingType 'P' rows are PTRs with the member, state-"
            "district office, and the as-filed FilingDate; each row links the "
            "source PDF by DocID. Transaction detail (asset, amount band, "
            "trade dates — the basis of the 45-day late-filing rule) lives "
            "inside those PDFs and is NOT parsed; this panel therefore shows "
            "WHO filed WHEN, never what was traded — no amounts or tickers "
            "are fabricated. The Senate eFD source is Akamai-blocked "
            "(disclosed as blocked, not circumvented through third-party "
            "APIs whose licenses fail the 7-gate). Party labels come from the "
            "house.gov current-member directory joined on district + last "
            "name (office-only, no name corroboration → null; candidates and "
            "former members never inherit the incumbent's party). Window "
            "2025-2026. Display-only, not a research claim; NOT part of "
            "any OOS pipeline."
        ),
    }
    (WEB / "politician_trades.json").write_text(
        json.dumps(_stamp(payload), indent=2, default=str)
    )
    print(
        f"[export-terminal] politician_trades: {payload['house']['total']} filings, "
        f"{payload['house']['members']} members, "
        f"years {payload['window_years']}",
        flush=True,
    )


def export_news_feed() -> None:
    """GDELT market news-feed stream (display-only, exploratory).

    Reads ``data/cache/news_feed.parquet`` (gitignored; produced by
    ``scripts/news_feed_fetch.py`` — one bounded GDELT Doc 2.0 artlist request
    per run, dedup key=exact URL, trailing 30-day window). Rows carry article
    METADATA only (title / url / domain / seendate / language / sourcecountry);
    the article itself stays at the publisher — every row links out, nothing is
    summarized or fabricated. Payload caps the item list at 150 newest while
    ``by_day`` / ``total`` cover the full retained window (honest counting).
    """
    from aionis.ingest.news_feed import DEFAULT_QUERY, DEFAULT_QUERY_ZHO, count_by_day

    fp = Path("data/cache/news_feed.parquet")
    if not fp.exists():
        print(
            "[export-terminal] SKIP news_feed: data/cache/news_feed.parquet "
            "not present (tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    df = pd.read_parquet(fp)
    if df.empty:
        return  # fetch-side warning already logged; keep last-committed JSON

    rows = df.to_dict("records")

    def _lang(r: dict) -> str:
        """Ingest's lang column is authoritative; a legacy eng-only parquet
        falls back to the API language field (never guessed from bytes)."""
        if r.get("lang"):
            return str(r["lang"])
        return "zho" if r.get("language") == "Chinese" else "eng"

    by_day = count_by_day(rows)
    dates = sorted(r["seendate"][:10] for r in rows if r.get("seendate"))
    items = [
        {
            "seendate": str(r["seendate"]),
            "title": str(r["title"]),
            "url": str(r["url"]),
            "domain": str(r["domain"]),
            "language": str(r["language"]),
            "lang": _lang(r),
            "sourcecountry": str(r["sourcecountry"]),
        }
        for r in rows[:150]
    ]
    n_zho = sum(1 for r in rows if _lang(r) == "zho")
    payload = {
        "status": "ok",
        # as_of = latest GDELT first-seen stamp in the retained window.
        "as_of": max(r["seendate"] for r in rows if r.get("seendate")),
        "window": {"start": dates[0], "end": dates[-1]},
        "query": f"{DEFAULT_QUERY} | {DEFAULT_QUERY_ZHO}",
        "total": int(len(rows)),
        "n_sources": int(df["domain"].nunique()),
        "n_zho": int(n_zho),
        "by_day": by_day,
        "items": items,
        "methodology": (
            "GDELT Doc 2.0 artlist — a machine index of worldwide news. TWO "
            "bounded requests per refresh (one per LANGUAGE LANE, the two "
            "fixed queries above, <=200 records each, >=15s host spacing; "
            "GDELT open data: URL/title/date/domain are facts, article "
            "copyright stays with the publishers), sort=datedesc (machine "
            "ordering, not editorial). The Chinese lane is domain-anchored "
            "on wallstreetcn.com (华尔街见闻 — a 财联社-style 7×24 financial "
            "newswire): 财联社 itself has ZERO GDELT crawl coverage and CJK "
            "phrase queries are rejected by the API ('phrase too short'), "
            "so a domain seed is the only proven form (probe evidence in "
            "docs/data-intake-gdelt-news-feed.md). lang = the ingest-resolved "
            "lane (API language field first, request provenance fallback; "
            "never guessed from title bytes). seendate is GDELT's first-seen "
            "UTC stamp (15-min resolution) — the display freshness anchor. "
            "Rows are metadata + outbound links only: no article text is "
            "stored, summarized or fabricated; missing source fields are "
            "shown empty, never guessed. Dedup key = exact URL WITHIN a "
            "lane; the two languages are different articles and are never "
            "collapsed across lanes. Coverage = whatever GDELT's crawl saw; "
            "gaps are gaps. The payload caps the item list at 150 newest "
            "while by_day/total cover the full trailing 30-day cache window. "
            "Display-only, not a research claim; NOT part of any OOS pipeline."
        ),
    }
    (WEB / "news_feed.json").write_text(
        json.dumps(_stamp(payload), indent=2, default=str)
    )
    print(
        f"[export-terminal] news_feed: {payload['total']} articles, "
        f"as_of {payload['as_of']}, {len(by_day)} days, "
        f"{payload['n_sources']} sources",
        flush=True,
    )


def export_politician_trades_tx() -> None:
    """STOCK Act — House PTR TRANSACTION-level panel (display-only).

    Reads ``data/cache/politician_trades_tx.parquet`` (+ ``_stats.json``;
    gitignored, produced by ``scripts/politician_trades_tx_fetch.py`` — the
    revived salvage parser: per-PDF transaction rows with ticker / asset /
    direction / statutory $ band / dates, plus the honest reconciliation
    counters). Party join reuses the filing-stream panel's district+last-name
    double corroboration (``join_party`` — candidates/former members stay
    null). The filing-stream panel above is untouched; this is the
    transaction-granularity companion (owner D4 gate).
    """
    fp = Path("data/cache/politician_trades_tx.parquet")
    stats_fp = Path("data/cache/politician_trades_tx_stats.json")
    if not fp.exists() or not stats_fp.exists():
        print(
            "[export-terminal] SKIP politician_trades_tx: data/cache/"
            "politician_trades_tx{.parquet,_stats.json} not present (tracked "
            "JSON retains last-committed value)",
            flush=True,
        )
        return

    df = pd.read_parquet(fp)
    stats = json.loads(stats_fp.read_text(encoding="utf-8"))
    if df.empty:
        print(
            "[export-terminal] SKIP politician_trades_tx: empty parquet "
            "(tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    from aionis.ingest.politician_trades import join_party

    directory_fp = Path("data/cache/house_directory.parquet")
    parties: list[str | None] = [None] * len(df)
    if directory_fp.exists():
        parties = join_party(df, pd.read_parquet(directory_fp))
    df["party"] = parties
    n_party = int(df["party"].notna().sum())

    # Full export (visible == total; cap is a payload-size safety net only).
    transactions = []
    for _, r in df.head(5000).iterrows():
        transactions.append({
            "member": str(r["member"]),
            "party": r["party"] if pd.notna(r["party"]) else None,
            "office": str(r["office"]),
            "ticker": str(r["ticker"]),
            "asset": str(r["asset"]),
            "type": str(r["asset_class"]),
            "direction": str(r["direction"]),
            "amount_range": str(r["amount_range"]),
            "transaction_date": str(r["transaction_date"].date()),
            "filing_date": str(r["filing_date"].date())
            if pd.notna(r["filing_date"]) else None,
            "days_late": int(r["days_late"]) if pd.notna(r["days_late"]) else None,
            "doc_url": str(r["doc_url"]),
        })

    by_party: dict[str, dict[str, int]] = {}
    for party_key, g in df.groupby(df["party"].fillna("unknown")):
        by_party[str(party_key)] = {
            "n_trades": int(len(g)),
            "n_buy": int((g["direction"] == "buy").sum()),
            "n_sell_partial": int((g["direction"] == "sell_partial").sum()),
            "n_sell_full": int((g["direction"] == "sell_full").sum()),
        }

    payload = {
        "status": "ok",
        # Latest as-filed FilingDate among the filings the rows came from.
        "as_of": str(df["filing_date"].dropna().max())
        if df["filing_date"].notna().any() else None,
        "year": int(stats.get("year", df["filing_year"].max())),
        "total": int(len(df)),
        "n_members": int(df["member"].nunique()),
        "n_tickered": int((df["ticker"] != "").sum()),
        "by_party": by_party,
        # STOCK Act 45-day clock, per transaction (filing - transacted).
        "late_filings": int((df["days_late"] > 45).sum()),
        "party_coverage": f"{n_party}/{len(df)}",
        "transactions": transactions,
        # Honest parsing reconciliation — never silently dropped rows.
        "parse": {
            "filings_total": int(stats.get("filings_total", 0)),
            "filings_processed": int(stats.get("filings_processed", 0)),
            "fetch_errors": int(len(stats.get("fetch_errors", []))),
            "no_text_pdfs": int(len(stats.get("no_text_pdfs", []))),
            "row_candidates": int(stats.get("row_candidates", 0)),
            "rows_parsed": int(stats.get("rows_parsed", 0)),
            "rows_exchanged": int(stats.get("rows_excluded", 0)),
            "parse_failures": int(
                stats.get("row_candidates", 0)
                - stats.get("rows_parsed", 0)
                - stats.get("rows_excluded", 0)
            ),
            "complete": bool(stats.get("complete", False)),
        },
        "senate": {
            "status": "blocked",
            "note": "efdsearch.senate.gov serves Akamai 'Access Denied' to plain GET — no first-party access; disclosed rather than routed through third parties.",
        },
        "methodology": (
            "STOCK Act congressional trading, v2 = TRANSACTION level. Source: "
            "the same U.S. House Clerk public-domain filings as the filing-"
            "stream panel, with the PTR PDFs themselves parsed (RC4-decrypted "
            "with the Python standard library; no third-party data). Each row "
            "is one transaction as filed: member, ticker (when the PDF "
            "carries one), asset description, buy vs sell (partial/full), the "
            "STATUTORY DISCLOSURE BAND (not an exact amount), transaction "
            "date, and filing date; days_late = filing - transacted against "
            "the 45-day STOCK Act clock. Parsing is disclosed, never silent: "
            "row_candidates counts every type+dates+amount anchor found; "
            "non-purchase/sale types (e.g. exchanges) are excluded and "
            "counted; parse_failures = candidates - rows - exchanges; "
            "no-text (scanned) PDFs are counted separately; an asset "
            "description may retain a brokerage annotation on wrapped rows. "
            "Party labels reuse the house.gov directory join (district + "
            "last name; candidates/former members stay null). Senate eFD is "
            "Akamai-blocked and disclosed. House-only, 2026 filings to date. "
            "Display-only, not a research claim; NOT part of any OOS "
            "pipeline."
        ),
    }
    (WEB / "politician_trades_tx.json").write_text(
        json.dumps(_stamp(payload), indent=2, default=str)
    )
    print(
        f"[export-terminal] politician_trades_tx: {payload['total']} transactions, "
        f"{payload['n_members']} members, late>45d {payload['late_filings']}, "
        f"parse failures {payload['parse']['parse_failures']}, as_of {payload['as_of']}",
        flush=True,
    )


def export_party_index() -> None:
    """Party opposition index + party follow portfolios (display-only).

    DERIVED panel: reads the committed ``politician_trades_tx.json`` payload
    written by ``export_politician_trades_tx`` (never the gitignored cache
    parquet) and aggregates it — zero new fetches. Per calendar month, for
    every ticker BOTH House parties traded, net direction (buys − sells) per
    party; the OPPOSITION share = fraction of both-directional common tickers
    signed opposite (D net-buy while R net-sell, or vice versa). The follow
    portfolios are the trailing 90-day top net-buy books per party — count-
    weighted SIGNAL lists only (the PTR carries statutory $ bands, not exact
    amounts, so dollar-weighting would be a lie): no prices, no returns, no
    performance claim. Display lane, never a research signal.
    """
    src = _dh_read("politician_trades_tx.json")
    if not isinstance(src, dict) or src.get("status") != "ok":
        print(
            "[export-terminal] SKIP party_index: politician_trades_tx.json "
            "not present or not ok (tracked JSON retains last-committed value)",
            flush=True,
        )
        return
    tx = [
        r
        for r in src.get("transactions", [])
        if r.get("ticker") and r.get("party") in ("D", "R")
    ]
    if not tx:
        print(
            "[export-terminal] SKIP party_index: no tickered D/R transactions "
            "in the source panel (tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    # ---- Monthly opposition series -------------------------------------
    months: dict[str, dict[str, dict]] = {}
    for r in tx:
        b = months.setdefault(r["transaction_date"][:7], {"D": {}, "R": {}})
        t = b[r["party"]].setdefault(r["ticker"], {"buy": 0, "sell": 0})
        t["buy" if r["direction"] == "buy" else "sell"] += 1

    month_rows: list[dict] = []
    detail: dict[str, list] = {}
    for m in sorted(months):
        dmap, rmap = months[m]["D"], months[m]["R"]
        common = sorted(set(dmap) & set(rmap))
        directional: list[dict] = []
        for tkr in common:
            d_net = dmap[tkr]["buy"] - dmap[tkr]["sell"]
            r_net = rmap[tkr]["buy"] - rmap[tkr]["sell"]
            if d_net == 0 or r_net == 0:
                continue
            row = {
                "ticker": tkr,
                "d_net": d_net,
                "r_net": r_net,
                "n_d": dmap[tkr]["buy"] + dmap[tkr]["sell"],
                "n_r": rmap[tkr]["buy"] + rmap[tkr]["sell"],
            }
            directional.append(row)
        opposed = [d for d in directional if (d["d_net"] > 0) != (d["r_net"] > 0)]
        month_rows.append({
            "month": m,
            "d_tx": sum(v["buy"] + v["sell"] for v in dmap.values()),
            "r_tx": sum(v["buy"] + v["sell"] for v in rmap.values()),
            "d_buy": sum(v["buy"] for v in dmap.values()),
            "r_buy": sum(v["buy"] for v in rmap.values()),
            "n_common": len(common),
            "n_directional": len(directional),
            "n_opposed": len(opposed),
            "opposition": round(len(opposed) / len(directional), 4) if directional else None,
        })
        detail[m] = sorted(
            directional, key=lambda d: (-(d["n_d"] + d["n_r"]), d["ticker"])
        )

    # Headline month = latest WITH both-directional common tickers (a sparse
    # current month honestly yields no opposition; the series still shows it
    # as null rather than dropping it).
    latest_month = next(
        (r for r in reversed(month_rows) if r["opposition"] is not None),
        month_rows[-1],
    )
    latest_detail = detail[latest_month["month"]]
    opposed_rows = [
        d for d in latest_detail if (d["d_net"] > 0) != (d["r_net"] > 0)
    ][:10]
    consensus_rows = [d for d in latest_detail if d["d_net"] > 0 and d["r_net"] > 0][:10]

    # ---- Trailing-90d follow portfolios --------------------------------
    from datetime import date, timedelta

    max_tx = max(r["transaction_date"] for r in tx)
    cutoff = (date.fromisoformat(max_tx) - timedelta(days=90)).isoformat()
    window = [r for r in tx if r["transaction_date"] >= cutoff]

    portfolios: dict[str, dict] = {}
    for p in ("D", "R"):
        rows = [r for r in window if r["party"] == p]
        agg: dict[str, dict] = {}
        for r in rows:
            a = agg.setdefault(
                r["ticker"], {"buy": 0, "sell": 0, "members": set(), "assets": {}}
            )
            a["buy" if r["direction"] == "buy" else "sell"] += 1
            a["members"].add(r["member"])
            if r.get("asset"):
                a["assets"][r["asset"]] = a["assets"].get(r["asset"], 0) + 1
        holdings = sorted(
            (
                {
                    "ticker": tkr,
                    "asset": max(a["assets"], key=a["assets"].get) if a["assets"] else "",
                    "n_buy": a["buy"],
                    "n_sell": a["sell"],
                    "net_buy": a["buy"] - a["sell"],
                    "n_members": len(a["members"]),
                }
                for tkr, a in agg.items()
            ),
            key=lambda h: (-h["net_buy"], -h["n_buy"], h["ticker"]),
        )[:10]
        portfolios[p] = {
            "n_tx": len(rows),
            "n_members": len({r["member"] for r in rows}),
            "holdings": holdings,
        }

    payload = {
        "status": "ok",
        "as_of": src.get("as_of"),
        "source_panel": "politician_trades_tx",
        # Latest transaction_date feeding the panel (window anchor).
        "window_anchor": max_tx,
        "window_days": 90,
        "n_source_tx": len(tx),
        "months": month_rows,
        "latest": {
            "month": latest_month["month"],
            "opposition": latest_month["opposition"],
            "opposed": opposed_rows,
            "consensus": consensus_rows,
        },
        "portfolios": portfolios,
        "methodology": (
            "Party opposition index + follow portfolios, DERIVED from the "
            "committed politician_trades_tx panel (House-only 2026 PTR PDF "
            "parses; zero new fetches). Opposition: per calendar month, for "
            "every ticker BOTH parties traded, net direction = buys − sells "
            "(count-weighted; the PTR discloses statutory $ bands, not exact "
            "amounts, so dollar-weighting would be fabricated precision); "
            "the index = share of both-directional common tickers signed "
            "opposite (D net-buy vs R net-sell or vice versa); null when no "
            "ticker carries both parties' net direction that month. Follow "
            "portfolios: trailing 90 days from the latest transaction date, "
            "top-10 tickers per party by net buy count — SIGNAL LISTS ONLY, "
            "no prices, no returns, no performance claim (display lane; live "
            "prices are display-only and never enter any pipeline). "
            "Unknown-party and un-tickered rows are excluded from the math "
            "and remain visible in the source panel."
        ),
    }
    (WEB / "party_index.json").write_text(
        json.dumps(_stamp(payload), indent=2, default=str)
    )
    print(
        f"[export-terminal] party_index: {len(month_rows)} months, latest "
        f"{latest_month['month']} opposition "
        f"{latest_month['opposition'] if latest_month['opposition'] is not None else 'n/a'} "
        f"({latest_month['n_opposed']}/{latest_month['n_directional']} directional), "
        f"portfolios D {portfolios['D']['n_tx']}tx / R {portfolios['R']['n_tx']}tx "
        f"since {cutoff}",
        flush=True,
    )


# --- Force-camp lineage graph (entity-relation projection) -------------------

_LG_LANES = ("13f", "def14a", "13dg")  # canonical lane order everywhere
_LG_LANE_OF = {"co_hold": "13f", "co_board": "def14a", "co_target": "13dg"}


def _lg_norm(s: str) -> str:
    """Trimmed-uppercase entity key — the ONLY identity rule of the graph
    (exact string equality after strip().upper(); no fuzzy, no lists)."""
    return s.strip().upper()


def export_lineage_graph() -> None:
    """Force-camp lineage graph — pairwise projections over COMMITTED panels.

    DERIVED panel (mirror ``export_party_index`` discipline): reads the four
    committed display JSONs and projects as-filed disclosure facts into an
    entity-relation graph — zero new fetches, zero research-face contact.
    Edge types (all weights are integer counts of shared items):
      co_hold   two curated managers' VISIBLE BOOKS (form13f latest-quarter,
                up-to-50-position projection; full books larger) share a
                position key (ticker, else CUSIP);
      co_board  two DEF 14A top persons seat the same company (exact company-
                name match against the boards[] export resolves a ticker);
      co_target two DIFFERENT filers separately filed stakes converging on
                the same target within the visible 13D/G windows. Filer names
                merge into an institution node ONLY by exact trimmed-uppercase
                name equality with a curated manager (no fuzzy, no hard-coded
                roster). Joint filings stay verbatim — members NOT DECOMPOSED;
                the overlaps are factual coincidences of separate filings, so
                neither coordination nor any consortium claim is implied.
    co_target weight semantics: one edge per endpoint pair; each common
    target contributes exactly one shared item, so w == number of distinct
    commonly-filed targets (== len(shared), the global panel invariant).
    Any source panel absent/not-ok ⇒ SKIP-and-retain (never an empty shell).
    """

    f13f = _dh_read("form13f.json")
    d14a = _dh_read("def14a_persons.json")
    g13 = _dh_read("stakes_13g.json")
    sm = _dh_read("smart_money.json")
    if not (
        isinstance(f13f, dict)
        and f13f.get("status") == "ok"
        and isinstance(f13f.get("managers"), list)
        and f13f["managers"]
        and isinstance(d14a, dict)
        and d14a.get("status") == "ok"
        and isinstance(d14a.get("top_persons"), list)
        and d14a["top_persons"]
        and isinstance(g13, dict)
        and g13.get("status") == "ok"
        and isinstance(g13.get("filings"), list)
        and g13["filings"]
        and isinstance(sm, dict)
        and isinstance(sm.get("recent_filings"), list)
        and sm["recent_filings"]
    ):
        _skip_retain(
            "lineage_graph",
            "form13f/def14a_persons/stakes_13g/smart_money panels absent or not ok",
        )
        return

    managers: list[dict] = f13f["managers"]
    top_persons: list[dict] = d14a["top_persons"]
    g_rows: list[dict] = g13["filings"]
    d_rows: list[dict] = sm["recent_filings"]

    # ---- Registries -------------------------------------------------------
    mgr_by_cik: dict[str, dict] = {}
    mgr_cik_by_norm: dict[str, str] = {}
    for m in managers:
        cik = str(m.get("cik") or "")
        name = str(m.get("name") or "")
        if not cik or not name:
            continue
        mgr_by_cik[cik] = m
        mgr_cik_by_norm[_lg_norm(name)] = cik

    nodes: dict[str, dict] = {}

    def _touch(
        nid: str, ntype: str, label: str, zh_label: str | None = None,
        cik: str | None = None,
    ) -> None:
        if nid not in nodes:
            nodes[nid] = {
                "id": nid,
                "type": ntype,
                "label": label,
                "zh_label": zh_label,
                "lanes": [],
                "cik": cik,
                "manager_routable": cik in mgr_by_cik if cik else False,
                "degree": {"co_hold": 0, "co_board": 0, "co_target": 0},
            }

    def _sorted_shared(full_shared: list) -> list:
        return sorted(full_shared, key=lambda s: json.dumps(s, sort_keys=True))

    edges_out: list[dict] = []

    # ---- co_hold: manager x manager visible-book intersection --------------
    books: dict[str, set] = {}  # cik -> position keys
    book_meta: dict[str, tuple] = {}  # key -> (ticker|null, issuer verbatim)
    for m in managers:
        cik = str(m.get("cik") or "")
        keys: set = set()
        for p in m.get("positions") or []:
            tk = p.get("ticker") or None
            k = f"T:{tk}" if tk else f"C:{p.get('cusip')}"
            keys.add(k)
            book_meta.setdefault(k, (tk, str(p.get("issuer") or "")))
        books[cik] = keys
    n_co_hold = 0
    ciks_sorted = sorted(c for c in books if c)
    for ca in ciks_sorted:
        na = f"i:{ca}"
        _touch(na, "institution", str(mgr_by_cik[ca].get("name") or ""),
               mgr_by_cik[ca].get("zh_name") or None, ca)
    for i, ca in enumerate(ciks_sorted):
        na = f"i:{ca}"
        for cb in ciks_sorted[i + 1:]:
            inter = sorted(books[ca] & books[cb])
            if not inter:
                continue
            nb = f"i:{cb}"
            n_co_hold += 1
            x, y = sorted([na, nb])
            edges_out.append({
                "a": x, "b": y, "type": "co_hold", "w": len(inter),
                "shared": [
                    {"k": k, "tk": book_meta[k][0], "issuer": book_meta[k][1]}
                    for k in inter[:8]
                ],
                "truncated": len(inter) > 8,
            })

    # ---- co_board: top-person seat overlap (exact boards-company match) ----
    boards: list[dict] = d14a.get("boards") or []
    board_tk: dict[str, str | None] = {}  # verbatim company -> ticker|null
    board_name_by_tk: dict[str, str] = {}
    for b in boards:
        comp = b.get("company")
        if not comp:
            continue
        board_tk.setdefault(comp, b.get("ticker") or None)
        if b.get("ticker"):
            board_name_by_tk.setdefault(str(b["ticker"]), str(comp))
    person_comps: dict[str, set] = {}
    person_label: dict[str, str] = {}
    for pr in top_persons:
        nm = str(pr.get("name") or "")
        pid = f"p:{_lg_norm(nm)}"
        person_label.setdefault(pid, nm)
        person_comps.setdefault(pid, set()).update(
            str(c) for c in pr.get("companies") or []
        )
    members_by_comp: dict[str, set] = {}
    for pid, comps in person_comps.items():
        for c in comps:
            members_by_comp.setdefault(c, set()).add(pid)
    seen_pair: set = set()
    for mem in members_by_comp.values():
        for pa, pb in itertools.combinations(sorted(mem), 2):
            if (pa, pb) in seen_pair or not (person_comps[pa] & person_comps[pb]):
                continue
            seen_pair.add((pa, pb))
            common = sorted(person_comps[pa] & person_comps[pb])
            _touch(pa, "person", person_label[pa])
            _touch(pb, "person", person_label[pb])
            full = [{"company": c, "tk": board_tk.get(c)} for c in common]
            edges_out.append({
                "a": pa, "b": pb, "type": "co_board", "w": len(common),
                "shared": full[:8], "truncated": len(full) > 8,
            })

    # ---- co_target: 13D u 13G window filers converging on one target -------
    groups: dict[str, list[tuple]] = {}  # norm-target -> [(norm-filer, tk, form)]
    target_verbatim: dict[str, str] = {}
    staker_label: dict[str, str] = {}

    def _ingest(fil: str, tgt: str, tk, form: str) -> None:
        nt = _lg_norm(tgt)
        nf = _lg_norm(fil)
        groups.setdefault(nt, []).append((nf, tk or None, str(form)))
        target_verbatim.setdefault(nt, tgt)
        staker_label.setdefault(nf, fil)

    for r in g_rows:
        _ingest(str(r.get("filer") or ""), str(r.get("target") or ""),
                r.get("ticker"), r.get("form"))
    for r in d_rows:
        _ingest(str(r.get("filer") or ""), str(r.get("target") or ""),
                r.get("ticker"), r.get("form"))

    def _endpoint(norm_fil: str) -> str:
        cik = mgr_cik_by_norm.get(norm_fil)
        if cik is not None:  # exact-name identity merge → institution node
            return f"i:{cik}"
        return f"s:{norm_fil}"

    joint: dict[tuple, dict] = {}  # (eid_u, eid_v) -> norm_target -> cell
    for nt, rows in groups.items():
        by_ep: dict[str, set] = {}
        group_tks = [tk for _, tk, _ in rows if tk]
        grp_tk = min(group_tks) if group_tks else None
        for nf, _tk, form in rows:
            by_ep.setdefault(_endpoint(nf), set()).add(form)
        eids = sorted(by_ep)
        if len(eids) < 2:
            continue  # no converging pair — never materialize a node
        for eid in eids:
            if eid.startswith("i:"):
                if eid not in nodes:
                    mi = mgr_by_cik[eid[2:]]
                    _touch(eid, "institution", str(mi.get("name") or ""),
                           mi.get("zh_name") or None, eid[2:])
            else:
                _touch(eid, "staker", staker_label.get(eid[2:]) or eid[2:])
        for eu, ev in itertools.combinations(eids, 2):
            forms = sorted(by_ep[eu] | by_ep[ev])
            joint.setdefault((eu, ev), {})[nt] = {
                "forms": "|".join(forms),
                "tk": grp_tk,
            }
    n_co_target = 0
    for (eu, ev), cells in joint.items():
        full = [
            {"target": target_verbatim[nt], "tk": cells[nt]["tk"],
             "forms": cells[nt]["forms"]}
            for nt in sorted(cells)
        ]
        # w == len(shared) is a GLOBAL panel invariant (schema contract):
        # one shared item per commonly-filed target, so the weight IS the
        # distinct common-target count (joint ROW depth lives inside each
        # item's "forms" repetition instead).
        full_sorted = _sorted_shared(full)
        edges_out.append({
            "a": eu, "b": ev, "type": "co_target", "w": len(full),
            "shared": full_sorted,
            "truncated": False,
        })
        if len(full) > 8:
            edges_out[-1]["shared"] = full_sorted[:8]
            edges_out[-1]["truncated"] = True
        n_co_target += 1

    # ---- lanes + degrees (single pass over the final edge list) ------------
    for e in edges_out:
        lane = _LG_LANE_OF[e["type"]]
        for nid in (e["a"], e["b"]):
            n = nodes[nid]
            n["degree"][e["type"]] += 1
            if lane not in n["lanes"]:
                n["lanes"].append(lane)
    lane_order = {v: i for i, v in enumerate(_LG_LANES)}
    for n in nodes.values():
        n["lanes"].sort(key=lambda ln: lane_order[ln])

    # ---- bridges: tickers appearing in >=2 evidence lanes -------------------
    uni_stocks = (_dh_read("stock_universe.json") or {}).get("stocks") or []
    universe_tks = {str(s.get("ticker")) for s in uni_stocks if s.get("ticker")}
    cd = _dh_read("companies_dir.json")
    dir_name_by_tk = (
        {
            str(c.get("ticker")): str(c.get("name"))
            for c in ((cd or {}).get("companies") or [])
            if c.get("ticker")
        }
        if isinstance(cd, dict)
        else {}
    )
    tk_managers: dict[str, set] = {}
    for m in managers:
        for p in m.get("positions") or []:
            if p.get("ticker"):
                tk_managers.setdefault(str(p["ticker"]), set()).add(
                    str(m.get("cik"))
                )
    tk_persons: dict[str, set] = {}
    for pid, comps in person_comps.items():
        done: set = set()
        for c in comps:
            tk = board_tk.get(c)
            if tk and tk not in done:
                done.add(tk)
                tk_persons.setdefault(tk, set()).add(pid)
    tk_stakers: dict[str, set] = {}
    for _nt, rows in groups.items():
        for nf, tk, _form in rows:
            if tk:
                tk_stakers.setdefault(str(tk), set()).add(_endpoint(nf))
    lane_sets = {
        "13f": set(tk_managers),
        "def14a": set(tk_persons),
        "13dg": set(tk_stakers),
    }
    bridges: list[dict] = []
    for tk in sorted(set().union(*lane_sets.values())):
        hits = [lane for lane in _LG_LANES if tk in lane_sets[lane]]
        if len(hits) < 2:
            continue
        bridges.append({
            "tk": tk,
            "name": board_name_by_tk.get(tk) or dir_name_by_tk.get(tk),
            "in": hits,
            "counts": {
                "managers": len(tk_managers.get(tk, set())),
                "persons": len(tk_persons.get(tk, set())),
                "stakers": len(tk_stakers.get(tk, set())),
            },
            "stock_routable": tk in universe_tks,
        })

    # ---- components (undirected connected components over the graph) --------
    parent_map = {nid: nid for nid in nodes}

    def find(x: str) -> str:
        while parent_map[x] != x:
            parent_map[x] = parent_map[parent_map[x]]
            x = parent_map[x]
        return x

    for e in edges_out:
        ra, rb = find(e["a"]), find(e["b"])
        if ra != rb:
            parent_map[ra] = rb
    comp_sizes: dict[str, int] = {}
    for nid in nodes:
        r = find(nid)
        comp_sizes[r] = comp_sizes.get(r, 0) + 1

    # ---- windows / coverage / payload ---------------------------------------
    g_dates = [r["date"] for r in g_rows if r.get("date")]
    d_dates = [r["date"] for r in d_rows if r.get("date")]
    as_of_candidates = [
        v
        for v in (
            f13f.get("as_of"), d14a.get("as_of"), g13.get("as_of"),
            sm.get("latest_date"),
        )
        if isinstance(v, str) and v
    ]
    n_isolated = sum(
        1 for c in ciks_sorted if nodes[f"i:{c}"]["degree"]["co_hold"] == 0
    )
    payload = {
        "status": "ok",
        "as_of": max(as_of_candidates) if as_of_candidates else None,
        "source_panels": ["form13f", "def14a_persons", "stakes_13g", "smart_money"],
        "n_nodes": len(nodes),
        "n_edges": len(edges_out),
        "nodes": [nodes[k] for k in sorted(nodes)],
        "edges": sorted(edges_out, key=lambda e: (e["type"], e["a"], e["b"])),
        "bridges": bridges,
        "components": {
            "n": len(comp_sizes),
            "largest": max(comp_sizes.values()) if comp_sizes else 0,
        },
        "windows": {
            "form13f_quarter": str(f13f.get("as_of")),
            "stakes_visible_dates": {
                "start": min(g_dates) if g_dates else None,
                "end": max(g_dates) if g_dates else None,
            },
            "smart_money_visible_dates": {
                "start": min(d_dates) if d_dates else None,
                "end": max(d_dates) if d_dates else None,
            },
        },
        "coverage": {
            "13f": {
                "basis": (
                    f"visible books: {len(managers)} curated managers "
                    f"x <=50 positions"
                ),
                "full_books_larger": True,
                "isolated_managers": n_isolated,
            },
            "def14a": {
                "basis": (
                    f"top_persons export: {len(top_persons)} most-seated of "
                    f"{d14a.get('n_persons_distinct')} upstream persons; "
                    f"{d14a.get('n_with_persons')}/{d14a.get('n_filings_processed')} "
                    f"filings with persons ({d14a.get('coverage_pct')}%)"
                ),
                "same_name_merges_possible": True,
            },
            "13dg": {
                "basis": (
                    f"visible windows only ({len(g_rows)} + {len(d_rows)} "
                    f"latest rows)"
                ),
                "joint_filing_members_not_decomposed": True,
            },
        },
        "methodology": (
            "Force-camp relationship graph DERIVED at export time from four "
            "COMMITTED panels (form13f x def14a_persons x stakes_13g union "
            "smart_money) — zero new fetches, display-only. Edges are pairwise "
            "projections over as-filed disclosure facts: co_hold = two curated "
            "managers' VISIBLE BOOKS (latest quarter, up to 50 positions each; "
            "the full books are larger) share a position key (ticker, else "
            "CUSIP); co_board = two proxy-statement top persons seat the same "
            "company (exact company-name match resolves the ticker); "
            "co_target = two different filers INDEPENDENTLY SEPARATELY FILED "
            "stakes converging on the same target issuer within the visible "
            "SC 13D/13G windows. Identity rule: a window filer merges into an "
            "institution node ONLY when its trimmed-uppercase name equals a "
            "curated manager's name exactly — no fuzzy matching, no name list. "
            "The three overlaps are factual coincidences of separate filings: "
            "joint filings stay verbatim (members NOT DECOMPOSED), no "
            "COORDINATION is implied and no consortium claim is made. Weights "
            "are integer counts of shared items (lists capped at 8, truncated "
            "flag set beyond). Coverage is bounded by construction — see the "
            "coverage.basis strings (visible books, a 50-person proxy export "
            "over the newest filings, latest filing windows only). A "
            "restatement of public SEC EDGAR disclosures only: NO PRICES, NO "
            "RETURNS, no performance claims; never part of any OOS pipeline."
        ),
    }
    rendered = json.dumps(_stamp(payload), indent=1, default=str)
    # Size gate. The design draft estimated ~110-140KB assuming co_hold
    # intersections averaging ~2 shared items; the ACTUAL committed books
    # intersect at mean w=4.6 (max 20), so the schema-faithful payload is
    # intrinsically ~410KB — no legal encoding fits the drafted 200KiB cap
    # without lying about issuers or dropping pinned detail. Cap bumped with
    # owner-visible disclosure (form4 export-cap 50→200 precedent): the
    # assertion still guards against runaway encoding bugs.
    size_b = len(rendered.encode())
    if size_b > 512 * 1024:
        raise AssertionError(
            f"lineage_graph payload {size_b}B > 512KiB cap "
            "(encoding bug, not a tuning knob)"
        )
    (WEB / "lineage_graph.json").write_text(rendered)
    print(
        f"[export-terminal] lineage_graph: {len(nodes)} nodes / "
        f"{len(edges_out)} edges (co_hold {n_co_hold}, co_board "
        f"{sum(1 for e in edges_out if e['type'] == 'co_board')}, "
        f"co_target {n_co_target}), {len(bridges)} bridges, components "
        f"{payload['components']['n']} (largest "
        f"{payload['components']['largest']}), as_of {payload['as_of']}",
        flush=True,
    )


def export_ark() -> None:
    """ARK Invest 8-ETF daily holdings — official CSVs (display-only).

    Reads the LATEST cached snapshot per fund from
    ``data/cache/ark_holdings/`` (gitignored; written by
    ``scripts/ark_holdings_fetch.py`` via ``aionis.ingest.ark_holdings`` —
    the exporter reuses that parser so cache and JSON can never disagree on
    row semantics). Top-10 per fund by weight + a family-overlap view
    (tickers held by ≥2 ARK funds — the "what does the whole family like"
    cut the reference site's institutions cluster carries). ARK keeps no CSV history:
    the dated cache snapshots ARE the time series; no prices, no returns,
    no performance claim. Display lane only.
    """
    cache = Path("data/cache/ark_holdings")
    csvs = sorted(cache.glob("*_*.csv")) if cache.exists() else []
    if not csvs:
        print(
            "[export-terminal] SKIP ark: data/cache/ark_holdings/ has no "
            "snapshots (tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    from aionis.ingest.ark_holdings import FUND_CSV_URLS, parse_csv

    latest: dict[str, tuple[str, Path]] = {}
    for fp in csvs:
        m = re.fullmatch(r"([A-Z]+)_(\d{8})\.csv", fp.name)
        if not m:
            continue
        tick, ymd = m.group(1), m.group(2)
        if tick not in FUND_CSV_URLS or tick not in latest or ymd > latest[tick][0]:
            latest[tick] = (ymd, fp)

    funds: list[dict] = []
    overlap: dict[str, dict] = {}
    for tick in FUND_CSV_URLS:
        if tick not in latest:
            continue  # a fund's fetch failed once — omitted, never guessed
        ymd, fp = latest[tick]
        as_of, rows, skipped = parse_csv(fp.read_text(encoding="utf-8"))
        rows = sorted(rows, key=lambda r: (-r["weight_pct"], r["ticker"]))
        funds.append({
            "ticker": tick,
            "fund": rows[0]["fund"] if rows else "",
            "as_of": as_of,
            "n_positions": len(rows),
            "skipped_rows": skipped,
            "top": [
                {
                    "ticker": r["ticker"],
                    "company": r["company"],
                    "weight_pct": r["weight_pct"],
                    "market_value": r["market_value"],
                }
                for r in rows[:10]
            ],
        })
        for r in rows:
            o = overlap.setdefault(r["ticker"], {"ticker": r["ticker"], "company": r["company"], "funds": [], "max_weight_pct": 0.0})
            o["funds"].append(tick)
            o["max_weight_pct"] = max(o["max_weight_pct"], r["weight_pct"])

    if not funds:
        print(
            "[export-terminal] SKIP ark: no parseable snapshots (tracked "
            "JSON retains last-committed value)",
            flush=True,
        )
        return
    shared = sorted(
        (o for o in overlap.values() if len(o["funds"]) >= 2),
        key=lambda o: (-len(o["funds"]), -o["max_weight_pct"], o["ticker"]),
    )[:20]

    payload = {
        "status": "ok",
        "as_of": max(f["as_of"] for f in funds),
        "n_funds": len(funds),
        "n_funds_expected": len(FUND_CSV_URLS),
        "funds": funds,
        "family_overlap": shared,
        "methodology": (
            "ARK Invest daily fund holdings, from ARK's own official Full "
            "Holdings CSVs on assets.ark-funds.com (free, public, published "
            "each trading day after close). The eight endpoint URLs were "
            "extracted once via browser from each fund page's live DOM "
            "(2026-08-23) — the fund pages are a JS shell with no href in "
            "raw HTML; a fund rename surfaces as an honest per-fund failure, "
            "never a silent gap. Rows: official weight/market value as "
            "published; skipped rows are counted and disclosed (the trailing "
            "disclaimer footer, warrant/unit rows with no ticker, CASHX "
            "cash rows). Top-10 per fund by weight; family overlap lists "
            "tickers held by 2+ ARK funds. ARK keeps no CSV history — the "
            "dated local snapshots are the only time series. Display-only, "
            "exploratory; no prices, no returns, no performance claim; NOT "
            "part of any research or OOS pipeline."
        ),
    }
    (WEB / "ark.json").write_text(
        json.dumps(_stamp(payload), indent=2, default=str)
    )
    print(
        f"[export-terminal] ark: {payload['n_funds']}/{payload['n_funds_expected']} "
        f"funds, {sum(f['n_positions'] for f in funds)} positions, "
        f"{len(shared)} family-overlap tickers, as_of {payload['as_of']}",
        flush=True,
    )


def export_theme_etfs() -> None:
    """Theme-ETF daily holdings — 10 issuer-official CSVs (display-only).

    Reads the LATEST cached snapshot per fund from
    ``data/cache/theme_etfs/`` (gitignored; written by
    ``scripts/theme_etfs_fetch.py`` via ``aionis.ingest.theme_etfs`` —
    the exporter reuses those parsers so cache and JSON can never disagree
    on row semantics). Ten thematic funds across two issuers (iShares /
    BlackRock and Global X / Mirae Asset — the theme dimensions the ARK
    panel does not carry: semiconductor, clean energy, broad AI, active AI,
    cloud, blockchain, lithium-battery, robotics, cybersecurity). Top-10
    per fund by official weight + a cross-fund resonance view (tickers held
    by 2+ of these theme ETFs, across issuers). Neither issuer keeps a CSV
    history: the dated cache snapshots ARE the time series; no prices, no
    returns, no performance claim. Display lane only.
    """
    cache = Path("data/cache/theme_etfs")
    csvs = sorted(cache.glob("*_*.csv")) if cache.exists() else []
    if not csvs:
        print(
            "[export-terminal] SKIP theme_etfs: data/cache/theme_etfs/ has no "
            "snapshots (tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    from aionis.ingest.theme_etfs import FUND_DEFS, parse_any

    latest: dict[str, tuple[str, Path]] = {}
    for fp in csvs:
        m = re.fullmatch(r"([A-Z]+)_(\d{8})\.csv", fp.name)
        if not m:
            continue
        tick, ymd = m.group(1), m.group(2)
        if tick not in FUND_DEFS or tick not in latest or ymd > latest[tick][0]:
            latest[tick] = (ymd, fp)

    funds: list[dict] = []
    overlap: dict[str, dict] = {}
    for tick, spec in FUND_DEFS.items():
        if tick not in latest:
            continue  # a fund's fetch failed once — omitted, never guessed
        ymd, fp = latest[tick]
        as_of, rows, skipped = parse_any(tick, fp.read_text(encoding="utf-8"))
        rows = sorted(rows, key=lambda r: (-r["weight_pct"], r["ticker"]))
        funds.append({
            "ticker": tick,
            "issuer": spec["issuer"],
            "fund": spec["fund"],
            "as_of": as_of,
            "n_positions": len(rows),
            "skipped_rows": skipped,
            "top": [
                {
                    "ticker": r["ticker"],
                    "company": r["company"],
                    "weight_pct": r["weight_pct"],
                    "market_value": r["market_value"],
                }
                for r in rows[:10]
            ],
        })
        for r in rows:
            o = overlap.setdefault(r["ticker"], {"ticker": r["ticker"], "company": r["company"], "funds": [], "max_weight_pct": 0.0})
            o["funds"].append(tick)
            o["max_weight_pct"] = max(o["max_weight_pct"], r["weight_pct"])

    if not funds:
        print(
            "[export-terminal] SKIP theme_etfs: no parseable snapshots (tracked "
            "JSON retains last-committed value)",
            flush=True,
        )
        return
    shared = sorted(
        (o for o in overlap.values() if len(o["funds"]) >= 2),
        key=lambda o: (-len(o["funds"]), -o["max_weight_pct"], o["ticker"]),
    )[:20]

    payload = {
        "status": "ok",
        "as_of": max(f["as_of"] for f in funds),
        "n_funds": len(funds),
        "n_funds_expected": len(FUND_DEFS),
        "funds": funds,
        "cross_fund_overlap": shared,
        "methodology": (
            "Thematic ETF daily holdings from the issuers' own official "
            "files — iShares/BlackRock latest-holdings.csv endpoints and "
            "Global X (Mirae Asset) dated full-holdings CSVs linked from "
            "each fund page (free, public, published every business day; "
            "all endpoint URLs verified live 2026-08-23 by downloading each "
            "file — Global X's date-in-filename links are re-extracted from "
            "the fund page's own HTML on every fetch, so a rename surfaces "
            "as an honest per-fund failure, never a silent gap). Rows: "
            "official weight/market value as published; iShares rows are "
            "kept for the Equity asset class only (futures/cash/FX legs "
            "skipped and counted), Global X rows with no ticker (cash/FX "
            "bookkeeping) are skipped and counted. Top-10 per fund by "
            "weight; the resonance table lists tickers held by 2+ of these "
            "theme ETFs across issuers. Candidates without a reachable "
            "free official file were honestly dropped (Amplify BLOK, "
            "Invesco, VanEck, First Trust, SPDR-XLS; see "
            "docs/data-intake-etf-holdings.md). Neither issuer keeps a CSV "
            "history — the dated local snapshots are the only time series. "
            "Display-only, exploratory; no prices, no returns, no "
            "performance claim; NOT part of any research or OOS pipeline."
        ),
    }
    (WEB / "theme_etfs.json").write_text(
        json.dumps(_stamp(payload), indent=2, default=str)
    )
    print(
        f"[export-terminal] theme_etfs: {payload['n_funds']}/{payload['n_funds_expected']} "
        f"funds, {sum(f['n_positions'] for f in funds)} positions, "
        f"{len(shared)} cross-fund overlap tickers, as_of {payload['as_of']}",
        flush=True,
    )


def export_reddit_trending() -> None:
    """ApeWisdom Reddit trending-stocks board (free public API; display-only).

    Reads ``data/cache/ape_wisdom_stocks.json`` (gitignored; written by
    ``scripts/ape_wisdom_fetch.py`` via ``aionis.ingest.ape_wisdom`` — the
    domain is apewisdom.io, no key, verified live 2026-08-23). First-party
    ranking fields stored verbatim (rank/ticker/name/mentions/upvotes/
    rank_24h_ago/mentions_24h_ago). The free API's pagination is DEAD as of
    verification day: the envelope declares 3 pages/290 tickers but serves
    page 1 only (100 rows) for every pagination form — the ingest trusts the
    envelope's own ``current_page`` echo, records served_pages/pagination_ok,
    and the panel discloses "visible = first 100 of a declared 290" rather
    than padding. A TODAY snapshot by definition (ApeWisdom keeps no
    history); the display lane's own Reddit collector panel is untouched.
    """
    fp = Path("data/cache/ape_wisdom_stocks.json")
    if not fp.exists():
        print(
            "[export-terminal] SKIP reddit_trending: data/cache/"
            "ape_wisdom_stocks.json not present (tracked JSON retains "
            "last-committed value)",
            flush=True,
        )
        return
    cache = json.loads(fp.read_text(encoding="utf-8"))
    rows = cache.get("rows") or []
    if not rows:
        print(
            "[export-terminal] SKIP reddit_trending: empty cache (tracked "
            "JSON retains last-committed value)",
            flush=True,
        )
        return

    tickers = [
        {
            "rank": int(r["rank"]),
            "ticker": str(r["ticker"]),
            "name": str(r.get("name") or ""),
            "mentions": int(r.get("mentions") or 0),
            "upvotes": int(r.get("upvotes") or 0),
            # First-party nullable 24h lags (null = unranked/unmentioned).
            "rank_24h_ago": int(r["rank_24h_ago"]) if r.get("rank_24h_ago") is not None else None,
            "mentions_24h_ago": (
                int(r["mentions_24h_ago"]) if r.get("mentions_24h_ago") is not None else None
            ),
        }
        for r in rows
        if r.get("ticker")
    ]
    # The ingest already dedupes exact (rank, ticker) pairs across pages; a
    # final stable sort by rank presents the coherent board.
    tickers.sort(key=lambda r: r["rank"])

    payload = {
        "status": "ok",
        "as_of": cache.get("fetched_at"),
        "source": "ApeWisdom (apewisdom.io) free public API — filter/stocks",
        "count_declared": int(cache.get("count") or 0),
        "n_rows": len(tickers),
        "served_pages": int(cache.get("served_pages") or 1),
        "pagination_ok": bool(cache.get("pagination_ok", True)),
        # Sibling filters' honest empty envelopes (coverage disclosure, not a
        # swap): all_posts/crypto returned count=0 on 2026-08-23.
        "sibling_filters": cache.get("probe") or {},
        "tickers": tickers,
        "methodology": (
            "Reddit trending-stocks board from ApeWisdom's free public JSON "
            "API (apewisdom.io — the .com domain does not connect; verified "
            "live via browser 2026-08-23, no key, no auth). ApeWisdom "
            "aggregates ticker mentions across subreddits (wallstreetbets & "
            "friends); peer /reddit boards disclose the same source. Fields "
            "are first-party and stored verbatim: rank, "
            "ticker, name, mentions, upvotes, and the 24h-ago rank/mentions "
            "lags (null = unranked then). Only the filter/stocks endpoint "
            "carried data on verification day — all-posts and crypto "
            "returned honest zero envelopes, recorded in sibling_filters. "
            "The free API's pagination is dead as of 2026-08-23: the "
            "envelope declares 3 pages/290 tickers but serves page 1 only "
            "(100 rows) for every pagination form (?page=N and path /N — "
            "browser-verified); the ingest trusts the envelope's own "
            "current_page echo and the board shows the honest first 100 of "
            "a declared 290, never padded. TODAY "
            "snapshot only: ApeWisdom keeps no history, so this panel is "
            "never PIT and never a research signal. Politeness: >=2s "
            "between page GETs. Display-only, NOT part of any research or "
            "OOS pipeline."
        ),
    }
    (WEB / "reddit_trending.json").write_text(
        json.dumps(_stamp(payload), indent=2, default=str)
    )
    top = tickers[0]
    print(
        f"[export-terminal] reddit_trending: {payload['n_rows']} tickers "
        f"(declared {payload['count_declared']}), top {top['ticker']} "
        f"{top['mentions']} mentions, as_of {payload['as_of']}",
        flush=True,
    )


def export_executives() -> None:
    """Officer/director-change filings — 8-K Item 5.02 stream (display-only).

    DERIVED panel: reads the ``form8k.json`` payload written by
    ``export_form8k`` (never the gitignored cache parquet) and filters the
    ``officer_changes`` category — 8-K Item 5.02 (officer departures/
    appointments, director elections). Filing-stream level BY DESIGN: one row
    per accession with company / filing date / full item list / EDGAR primary-
    doc link. Person-level extraction (names, roles, appointed-vs-departed
    direction) from 8-K free text is unreliable and is DEFERRED — an honest
    omission beats a guessed name (same v1 boundary as /congress PTR).
    """
    f8 = _dh_read("form8k.json")
    if not isinstance(f8, dict) or f8.get("status") != "ok":
        print(
            "[export-terminal] SKIP executives: form8k.json not present or not "
            "ok (tracked JSON retains last-committed value)",
            flush=True,
        )
        return

    events = [
        {
            "company": str(e["company"]),
            "ticker": str(e["ticker"]),
            "filing_date": str(e["filing_date"]),
            "items": [i for i in e.get("items", [])],
            "doc_url": str(e["doc_url"]),
        }
        for e in f8.get("events", [])
        if e.get("category") == "officer_changes"
    ]
    by_company: dict[str, int] = {}
    for e in events:
        by_company[e["company"]] = by_company.get(e["company"], 0) + 1
    # Count-desc then name — deterministic pill order for the view.
    by_company = dict(sorted(by_company.items(), key=lambda kv: (-kv[1], kv[0])))
    dates = [e["filing_date"] for e in events]
    # The universe claim is DYNAMIC on purpose: the /events panel's bounded
    # issuer set has been widened before (5 → 50) and a hardcoded count here
    # silently became a false disclosure (caught 2026-08-28).
    universe_issuers = f8.get("issuers")
    payload = {
        "status": "ok",
        "as_of": max(dates) if dates else None,
        "total": len(events),
        "issuers": len({e["ticker"] for e in events}),
        "window": {
            "start": min(dates) if dates else None,
            "end": max(dates) if dates else None,
        },
        "events": events,
        "by_company": by_company,
        "methodology": (
            "SEC Form 8-K Item 5.02 officer/director-change filings — DERIVED "
            "from the committed form8k panel (category 'officer_changes'; "
            "public domain, 17 U.S.C. §105, filed-date PIT). v1 is "
            "FILING-STREAM level: one row per 8-K accession with the company, "
            "filing date, full item list and EDGAR primary-document link. "
            "Person-level extraction (who, which role, appointed vs departed) "
            "is DEFERRED: parsing names from 8-K free text is unreliable and "
            "an honest omission beats a guessed name — the same v1 boundary "
            "as the /congress PTR panel. Inherits the /events panel's "
            + (
                f"bounded {universe_issuers}-issuer universe and its "
                f"{min(dates) if dates else '?'}..{max(dates) if dates else '?'} window. "
            )
            + "Display-only, "
            "exploratory, not a research claim; NOT part of any OOS pipeline."
        ),
    }
    (WEB / "executives.json").write_text(json.dumps(_stamp(payload), indent=2))
    print(
        f"[export-terminal] executives: {payload['total']} Item 5.02 filings, "
        f"{payload['issuers']} issuers, as_of {payload['as_of']}",
        flush=True,
    )




def main(*, pass2: bool = False, full: bool = False) -> None:
    # B3: pass-2 incremental mode (see _PASS2_SKIP_UNCHANGED). Default flags =
    # the historical unconditional full export (CI unchanged); --full
    # overrides --pass2 (the fallback the evening lane keeps for forensics).
    import export.runner as _runner_mod
    _runner_mod._PASS2_SKIP_UNCHANGED = pass2 and not full
    if _runner_mod._PASS2_SKIP_UNCHANGED:
        print("[export-terminal] pass-2 mode: zero-change panels (on-disk == "
              "HEAD, no newer inputs) will be skipped; --full disables",
              flush=True)
    try:
        _run_all_exporters()
    finally:
        _runner_mod._PASS2_SKIP_UNCHANGED = False
        _HEAD_READER.close()  # no lingering child past the run


def _run_all_exporters() -> None:
    # Daily CI refresh on a fresh checkout lacks the gitignored runs/ research
    # artifacts (OOS scores, panels, surveys) and some data/cache caches. Guard
    # every exporter so a missing source skips (tracked JSON keeps its value)
    # instead of crashing the whole refresh. Only FileNotFoundError is swallowed.
    # Shared payloads (reused from the Quarto exporter, redirected to web/).
    _safe_export("sigma_survey", eq.export_sigma_survey)
    _safe_export("bps_sweep", eq.export_bps_sweep)
    _safe_export("power_floor", eq.export_power_floor)
    _safe_export("evidence", eq.export_evidence)
    _safe_export("ic_monthly", eq.export_ic_monthly)
    _safe_export("score_diagnostics", eq.export_score_diagnostics)
    # Terminal-specific.
    picks = _safe_export("picks", export_picks)
    if picks is not None:
        latest, n_total = picks
        _safe_export("metrics", export_metrics, latest, n_total)
    _safe_export("sector_breakdown", export_sector_breakdown)
    _safe_export("picks_backtest", export_picks_backtest)
    _safe_export("taco", export_taco)
    _safe_export("freight_taco", export_freight_taco)
    _safe_export("companies_dir", export_companies_dir)
    _safe_export("korea_proxy", export_korea_proxy)
    _safe_export("pick_conviction", export_pick_conviction)
    _safe_export("themes", export_themes)
    _safe_export("theme_signals", export_theme_signals)
    _safe_export("model_health", export_model_health)
    _safe_export("calibration_reliability", export_calibration_reliability)
    _safe_export("cot", export_cot)
    _safe_export("form4", export_form4)
    _safe_export("form8k", export_form8k)
    _safe_export("news_feed", export_news_feed)
    _safe_export("form_ipo", export_form_ipo)
    _safe_export("form_d", export_form_d)
    _safe_export("form_def14a", export_form_def14a)
    # def14a_persons reads its own parse cache written by the persons fetch —
    # directly after the stream panel it profiles.
    _safe_export("def14a_persons", export_def14a_persons)
    # filing_stream (v2) reads its own direct-query parquet — order no longer
    # depends on the per-form panels, but keep it here (before the freshness
    # map / catalog that index it).
    _safe_export("filing_stream", export_filing_stream)
    _safe_export("politician_trades", export_politician_trades)
    _safe_export("politician_trades_tx", export_politician_trades_tx)
    # party_index derives from the committed politician_trades_tx.json written
    # just above — keep directly after it, before the freshness map.
    _safe_export("party_index", export_party_index)
    _safe_export("form13f", export_form13f)
    # Home star-card digest derives from the committed form13f.json written
    # just above — directly after it, before the freshness map / catalog.
    _safe_export("form13f_stars", export_form13f_stars)
    _safe_export("filers13f", export_form13f_dir)
    _safe_export("market_context", export_market_context)
    _safe_export("macro_drivers", export_macro_drivers)
    _safe_export("smart_money", export_smart_money)
    _safe_export("stakes_13g", export_stakes13g)
    _safe_export("ark", export_ark)
    _safe_export("theme_etfs", export_theme_etfs)
    _safe_export("reddit_meta", export_reddit_meta)
    _safe_export("reddit_trending", export_reddit_trending)
    _safe_export("ledger_audit", export_ledger_audit)
    # horizon_robustness projects the latest exploratory sensitivity_horizon
    # ledger row (READ-ONLY) — before the freshness map / catalog that index it.
    _safe_export("horizon_robustness", export_horizon_robustness)
    _safe_export("headline_provenance", export_headline_provenance)
    # model_card lifts the frozen confirmatory run artifacts + tracked headline
    # metrics into one hash-pinned card (READ-ONLY) — before the freshness map
    # / catalog that index it. The daily lane runs in DISCLOSURE mode: uv.lock
    # legally drifts after a freeze, and a strict raise here would abort main()
    # mid-run (observed live: everything after this line silently skipped while
    # the lineage contract test then ran against the STALE committed panel).
    # Strict mode stays available for standalone verification invocations.
    _safe_export(
        "model_card",
        export_model_card,
        allow_uv_lock_drift=True,
    )
    # model_inventory reconciles the tracked ledger's confirmatory:first runs
    # against the frozen run directories + lists config-only commits honestly
    # (READ-ONLY) — before the freshness map / catalog that index it.
    _safe_export("model_inventory", export_model_inventory)
    _safe_export("provider_vintage", export_provider_vintage)
    _safe_export("ic_deciles", export_ic_deciles)
    # Per-stock view joins the corroboration JSONs above — keep after them.
    _safe_export("stock_universe", export_stock_universe)
    # Executives derives from the committed form8k.json written above — after
    # form8k, before the freshness map / catalog that index it.
    _safe_export("executives", export_executives)
    # Knowledge shelf reads repo files directly (no panel deps) — anywhere
    # before the freshness map / catalog that index it. The per-phase meta
    # dossiers must exist BEFORE the shelf so its sha pinning covers them.
    import export_research_dossier as _erd

    _safe_export("phase_dossier_meta", _erd.export_phase_dossier_meta)
    _safe_export("knowledge_shelf", export_knowledge_shelf)
    # R2-full S1 evidence matrix manifest: five-claim digests over differential
    # files + the atlas/dossier artifact shas on disk. Canonical order: panels
    # (above) -> atlas -> dossier (standalone scripts) -> THIS -> shelf re-run
    # if atlas/dossier changed after it. Raises on ledger/sig mismatch.
    import export_evidence_html as _evh

    _safe_export("evidence_matrix", _evh.export_evidence_matrix_manifest)
    # lineage_graph derives from the COMMITTED form13f / def14a_persons /
    # stakes_13g / smart_money JSONs written above (never from caches) — must
    # run before the freshness map / catalog that index it.
    _safe_export("lineage_graph", export_lineage_graph)
    # Freshness map reads every panel's committed JSON — must run last.
    _safe_export("data_health", export_data_health)
    # API catalog reads data_health — run after it.
    _safe_export("api_catalog", export_api_catalog)
    # Round 213: the what-changed registry LAST (it summarizes this run's
    # captured deltas; running it through _safe_export too would make the
    # file its own last entry — call directly instead).
    export_panel_changes()
    written = sorted(p.name for p in WEB.glob("*.json"))
    print(f"[export-terminal] wrote {len(written)} files to {WEB}/: {written}", flush=True)


if __name__ == "__main__":
    import argparse

    _parser = argparse.ArgumentParser(
        description="Export aggregated data for the Next.js fintech terminal.",
    )
    _parser.add_argument(
        "--pass2", action="store_true",
        help=(
            "Pass-2 incremental mode (evening lane's second run): skip an "
            "exporter whose on-disk panel already equals its committed HEAD "
            "fingerprint and has no input artifact newer than the panel. "
            "Skipped panels still appear in panel_changes as honest no-ops."
        ),
    )
    _parser.add_argument(
        "--full", action="store_true",
        help=(
            "Force a full export even under --pass2 (forensics fallback; "
            "the default with no flags is already a full export — this is "
            "the CI contract)."
        ),
    )
    _args = _parser.parse_args()
    main(pass2=_args.pass2, full=_args.full)
