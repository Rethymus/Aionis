"""Export aggregated data for the Next.js fintech terminal (web/src/data/aionis/).

Writes tracked JSON payloads so the terminal renders at build time (CI) without
the gitignored runs/*.parquet. Reuses ``export_quarto_data`` for the shared
payloads (evidence / power_floor / ic_monthly / sigma_survey / bps_sweep), then
adds terminal-specific picks / shorts / metrics from the confirmatory OOS scores.

Re-run whenever results change (the data/ files are committed). Writes ONLY to
web/src/data/aionis/; never touches runs/ledger.jsonl or frozen surfaces.

Usage::

    uv run python scripts/export_terminal_data.py"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from export.cli import (
    main as main,
)
from export.common import (
    _CALIBRATION_PANEL_COLUMNS as _CALIBRATION_PANEL_COLUMNS,
)
from export.common import (
    _LONG_PANEL_CACHE as _LONG_PANEL_CACHE,
)
from export.common import (
    WEB as WEB,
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
from export.common import (
    eq as eq,
)
from export.gitio import (
    _COMMITTED_FP_CACHE as _COMMITTED_FP_CACHE,
)
from export.gitio import (
    _HEAD_READER as _HEAD_READER,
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
    export_ark as export_ark,
)
from export.panels_altdata import (
    export_executives as export_executives,
)
from export.panels_altdata import (
    export_korea_proxy as export_korea_proxy,
)
from export.panels_altdata import (
    export_lineage_graph as export_lineage_graph,
)
from export.panels_altdata import (
    export_news_feed as export_news_feed,
)
from export.panels_altdata import (
    export_party_index as export_party_index,
)
from export.panels_altdata import (
    export_politician_trades as export_politician_trades,
)
from export.panels_altdata import (
    export_politician_trades_tx as export_politician_trades_tx,
)
from export.panels_altdata import (
    export_reddit_trending as export_reddit_trending,
)
from export.panels_altdata import (
    export_theme_etfs as export_theme_etfs,
)
from export.panels_filings import (
    _FORM_IPO_PARQUET as _FORM_IPO_PARQUET,
)
from export.panels_filings import (
    export_def14a_persons as export_def14a_persons,
)
from export.panels_filings import (
    export_filing_stream as export_filing_stream,
)
from export.panels_filings import (
    export_form8k as export_form8k,
)
from export.panels_filings import (
    export_form13f as export_form13f,
)
from export.panels_filings import (
    export_form13f_dir as export_form13f_dir,
)
from export.panels_filings import (
    export_form13f_stars as export_form13f_stars,
)
from export.panels_filings import (
    export_form_d as export_form_d,
)
from export.panels_filings import (
    export_form_def14a as export_form_def14a,
)
from export.panels_filings import (
    export_form_ipo as export_form_ipo,
)
from export.panels_filings import (
    export_stock_universe as export_stock_universe,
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
    export_api_catalog as export_api_catalog,
)
from export.panels_health import (
    export_data_health as export_data_health,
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
    export_ledger_audit as export_ledger_audit,
)
from export.panels_market import (
    export_macro_drivers as export_macro_drivers,
)
from export.panels_market import (
    export_market_context as export_market_context,
)
from export.panels_market import (
    export_reddit_meta as export_reddit_meta,
)
from export.panels_market import (
    export_smart_money as export_smart_money,
)
from export.panels_market import (
    export_stakes13g as export_stakes13g,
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
    export_headline_provenance as export_headline_provenance,
)
from export.panels_model import (
    export_horizon_robustness as export_horizon_robustness,
)
from export.panels_model import (
    export_ic_deciles as export_ic_deciles,
)
from export.panels_model import (
    export_model_card as export_model_card,
)
from export.panels_model import (
    export_model_inventory as export_model_inventory,
)
from export.panels_model import (
    export_provider_vintage as export_provider_vintage,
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
    export_calibration_reliability as export_calibration_reliability,
)
from export.panels_picks import (
    export_companies_dir as export_companies_dir,
)
from export.panels_picks import (
    export_cot as export_cot,
)
from export.panels_picks import (
    export_form4 as export_form4,
)
from export.panels_picks import (
    export_freight_taco as export_freight_taco,
)
from export.panels_picks import (
    export_metrics as export_metrics,
)
from export.panels_picks import (
    export_model_health as export_model_health,
)
from export.panels_picks import (
    export_pick_conviction as export_pick_conviction,
)
from export.panels_picks import (
    export_picks as export_picks,
)
from export.panels_picks import (
    export_picks_backtest as export_picks_backtest,
)
from export.panels_picks import (
    export_sector_breakdown as export_sector_breakdown,
)
from export.panels_picks import (
    export_taco as export_taco,
)
from export.panels_picks import (
    export_theme_signals as export_theme_signals,
)
from export.panels_picks import (
    export_themes as export_themes,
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
    _safe_export as _safe_export,
)
from export.runner import (
    export_panel_changes as export_panel_changes,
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
    export_knowledge_shelf as export_knowledge_shelf,
)

if __name__ == "__main__":
    from export.cli import cli_entry

    cli_entry()
