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

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from export.common import (
    _CALIBRATION_PANEL_COLUMNS as _CALIBRATION_PANEL_COLUMNS,
)
from export.common import (
    _LONG_PANEL_CACHE as _LONG_PANEL_CACHE,
)
from export.common import (
    WEB,
    eq,
)
from export.common import (
    _committed_json as _committed_json,
)
from export.common import (
    _dh_read as _dh_read,
)
from export.common import (
    _load_long_panel as _load_long_panel,
)
from export.common import (
    _load_ticker_metadata as _load_ticker_metadata,
)
from export.common import (
    _skip_retain as _skip_retain,
)
from export.common import (
    _stamp as _stamp,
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
from export.panels_altdata import (
    _LG_LANE_OF as _LG_LANE_OF,
)
from export.panels_altdata import (
    _LG_LANES as _LG_LANES,
)
from export.panels_altdata import (
    _lg_norm as _lg_norm,
)
from export.panels_altdata import (
    export_ark,
    export_executives,
    export_korea_proxy,
    export_lineage_graph,
    export_news_feed,
    export_party_index,
    export_politician_trades,
    export_politician_trades_tx,
    export_reddit_trending,
    export_theme_etfs,
)
from export.panels_filings import (
    _FORM_IPO_PARQUET as _FORM_IPO_PARQUET,
)
from export.panels_filings import (
    export_def14a_persons,
    export_filing_stream,
    export_form8k,
    export_form13f,
    export_form13f_dir,
    export_form13f_stars,
    export_form_d,
    export_form_def14a,
    export_form_ipo,
    export_stock_universe,
)
from export.panels_health import (
    _API_LICENSE as _API_LICENSE,
)
from export.panels_health import (
    _DATA_HEALTH_MANIFEST as _DATA_HEALTH_MANIFEST,
)
from export.panels_health import (
    _DH_CADENCE as _DH_CADENCE,
)
from export.panels_health import (
    _DH_DAILY as _DH_DAILY,
)
from export.panels_health import (
    _DH_FROZEN as _DH_FROZEN,
)
from export.panels_health import (
    _dh_as_of as _dh_as_of,
)
from export.panels_health import (
    _dh_days_since as _dh_days_since,
)
from export.panels_health import (
    _dh_last_month_of_series as _dh_last_month_of_series,
)
from export.panels_health import (
    _dh_rows as _dh_rows,
)
from export.panels_health import (
    _source_health as _source_health,
)
from export.panels_health import (
    export_api_catalog,
    export_data_health,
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
