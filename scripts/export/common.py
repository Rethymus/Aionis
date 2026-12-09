"""Shared kernel for the terminal export panels (2026-12-09 monolith split).

WEB/eq bridge, snapshot stamping, ticker-metadata and column-pruned panel
readers, strict-JSON helper, committed-panel reader, retain guards. Move-only
cut from export_terminal_data.py; import-time side effects (WEB.mkdir,
eq.OUT redirect) keep their original order here (design invariant I3)."""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path

import export_quarto_data as eq  # reuse the shared payload builders
import pandas as pd

WEB = Path("web/src/data/aionis")
WEB.mkdir(parents=True, exist_ok=True)
# Redirect the shared builders' output dir to the terminal data folder.
eq.OUT = WEB


def _stamp(payload: dict) -> dict:
    """Inject an ISO-UTC snapshot timestamp (PIT honesty on the display layer).

    Owner directive: every terminal panel must show 'as of when' so a visitor
    can judge freshness. Mutates + returns the payload for chaining. Centralized
    so all export_* writers carry a consistent ``snapshot_ts`` without per-function
    drift.
    """
    payload["snapshot_ts"] = datetime.now(timezone.utc).isoformat()
    return payload


def _load_ticker_metadata() -> pd.DataFrame:
    """Load cached ticker→(name, sector) map (built by scripts/build_ticker_metadata.py).

    Returns an empty-frame fallback if the cache is missing (export must never
    block on metadata — picks render with empty name/sector instead).
    """
    fp = Path("data/cache/ticker_metadata.parquet")
    if not fp.exists():
        return pd.DataFrame(columns=["ticker", "region", "name", "sector"])
    return pd.read_parquet(fp)


# B3: the calibration/drift exporters used to re-read the FULL price panels
# (US track_b_panel: ~1.19M rows x 30 cols; CN) — five identical full loads
# per export run where every consumer touches only
# [date, ticker, forward_return_h]. One cached, column-pruned read per panel
# per run; each caller gets a fresh COPY so downstream mutation (e.g.
# picks_backtest's to_datetime on `date`) can never cross-contaminate
# consumers. READ-side only: no panel file is ever written here.
_CALIBRATION_PANEL_COLUMNS = ["date", "ticker", "forward_return_h"]
_LONG_PANEL_CACHE: dict[str, pd.DataFrame] = {}


def _load_long_panel(path_text: str, *, must_exist: bool = False) -> pd.DataFrame:
    """Column-pruned long price-panel read, loaded ONCE per export run.

    ``must_exist=True`` preserves the strict skip semantics of exporters that
    deliberately let a missing panel raise FileNotFoundError (the _safe_export
    guard then retains the tracked JSON); the tolerant default returns an
    empty column-less frame — byte-identical downstream behavior to the old
    ``if exists else DataFrame()`` fallbacks."""
    cached = _LONG_PANEL_CACHE.get(path_text)
    if cached is None:
        path = Path(path_text)
        if not path.exists():
            if must_exist:
                raise FileNotFoundError(2, "No such file or directory", path_text)
            return pd.DataFrame()
        cached = pd.read_parquet(path, columns=_CALIBRATION_PANEL_COLUMNS)
        _LONG_PANEL_CACHE[path_text] = cached
    return cached.copy()


def _enrich_with_metadata(df: pd.DataFrame, meta: pd.DataFrame) -> pd.DataFrame:
    """Left-join OOS scores with ticker metadata. Missing names ⇒ empty string."""
    if meta.empty:
        df = df.copy()
        df["name"] = ""
        df["sector"] = ""
        return df
    return df.merge(meta[["ticker", "name", "sector"]], on="ticker", how="left").fillna(
        {"name": "", "sector": ""}
    )


def _calibration_disclaimer(calibration: dict) -> str:
    """Honest null-aware disclosure, shown beside every prob_up readout."""
    regions = calibration.get("regions", {})
    parts = []
    for r, payload in regions.items():
        m = payload["meta"]  # CalibrationMeta dataclass
        br = m.base_rate
        spread = m.prob_max - m.prob_min
        parts.append(
            f"{r.upper()}: {m.n_pairs}-pair calibration, base rate "
            f"{br:.2f}, calibrated range [{m.prob_min:.2f}, "
            f"{m.prob_max:.2f}] (spread {spread:.2f})"
        )
    return (
        "Model-readout probabilities (NOT investment advice). Method: "
        f"{calibration.get('method', 'platt')} calibration on historical OOS "
        "(score, realized forward-return) pairs; latest month predicted "
        "out-of-sample. Research verdict (ledger #49): combined rank-IC "
        "−0.0088, NULL — model discrimination is weak; calibrated probabilities "
        "cluster near the base rate. "
        + " | ".join(parts)
    )


def _committed_json(name: str):
    """Parsed committed panel JSON (``web/src/data/aionis/<name>``), or None
    when absent/malformed — the retain-guard's view of the tracked value."""
    try:
        return json.loads((WEB / name).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 — missing optional payload -> None (skip-and-retain)
        return None


def _skip_retain(panel: str, reason: str) -> None:
    """Degenerate-output retain guard (macro_drivers precedent, generalized
    2026-08-22): a local run without the gitignored research caches (price
    panels, ticker metadata) must never clobber a live committed panel with an
    empty/partial shell — SKIP and keep the tracked JSON instead. Mirrors the
    cot/form4/ipo 'retain last-committed value' convention."""
    print(
        f"[export-terminal] SKIP {panel}: {reason} "
        "(tracked JSON retains last-committed value)",
        flush=True,
    )


def _strict_jsonable(obj):
    """Recursively map NaN/±Inf floats to None so the payload is STRICT JSON.

    Python's json silently EMITS bare NaN (allow_nan default) and just as
    silently reads it back — so every Python-side gate tolerated it while
    Turbopack/browsers (strict parsers) rejected the file outright (the
    2026-09-11 publish-site outage: theme_signals strength=NaN on a
    degenerate cross-section). Display semantics: a non-computable strength
    IS an honest null.
    """
    if isinstance(obj, float):
        return None if (math.isnan(obj) or math.isinf(obj)) else obj
    if isinstance(obj, dict):
        return {k: _strict_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_strict_jsonable(v) for v in obj]
    return obj


def _dh_read(fname: str):
    """Load a committed panel JSON defensively (missing/malformed → None)."""
    try:
        return json.loads((WEB / fname).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None


# Ledger scan helpers sunk here at wave-2 step 5 (design 1.4 B-cluster
# members with 5 cross-cluster consumers: metrics/picks B, ledger_audit D,
# model_card/model_inventory E, horizon_robustness F, headline G-partial;
# same sink-to-shared-kernel precedent as _dh_read, design 3 step 1).
def _read_ledger_rows() -> list[tuple[int, dict]]:
    """Read runs/ledger.jsonl into (row_number, dict) pairs (READ-ONLY).

    Shared by the metrics + provenance + audit exports so the hero number's
    display source is the SAME ledger scan in every consumer — a single edit
    to the ledger propagates to all surfaces atomically, eliminating the
    "metrics.json desyncs from the ledger" structural gap. Returns [] if the
    ledger is absent (fresh CI checkout).
    """
    ledger_path = Path("runs/ledger.jsonl")
    if not ledger_path.exists():
        return []
    rows: list[tuple[int, dict]] = []
    for i, line in enumerate(ledger_path.read_text(encoding="utf-8").splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        try:
            rows.append((i, json.loads(line)))
        except json.JSONDecodeError:
            continue
    return rows


def _find_climax_row() -> tuple[int, dict] | None:
    """Find the confirmatory climax row (the headline claim's source).

    The ledger has multiple ``confirmatory:first`` rows (Phase B/C/D/E1 each
    have one for their own estimand), but only ONE is the headline Track C
    climax that carries the gated estimand: it has BOTH a nested
    ``combined_ic.mean`` dict (the rank-IC series result) AND a ``jt_gate``
    (the Jennison-Turnbull equivalence gate). The earlier-phase confirmatory
    rows lack both (different, non-gated estimands). Requiring both is an
    unfakeable discriminator — it cannot accidentally pick a Phase B row. We
    still scan (no hardcoded row number) so the function survives ledger
    growth. This is the single source of truth shared by export_metrics and
    export_headline_provenance.
    """
    for i, d in _read_ledger_rows():
        if d.get("event") == "confirmatory:first":
            cic = d.get("combined_ic")
            if isinstance(cic, dict) and "mean" in cic and "jt_gate" in d:
                return (i, d)
    return None
