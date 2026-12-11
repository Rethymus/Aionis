"""Bounded US IPO registration/pricing fetch (display-only, exploratory).

Whole-market EDGAR EFTS query (form-level, no CIK — IPO filers are not a
known universe) over a fixed ~120-day window anchored at 2026-04-25 (the
panel is a RECENT filing stream, like form8k's 2026-05-01 anchor; the window
only grows). Two root forms: ``S-1`` (expands to S-1/A) -> status ``filed``,
``424B4`` -> status ``priced``. Polite (>=2s host spacing via ``_policy_get``
— ~12 EFTS page requests total for ~1,000 filings), idempotent (per
root-form EFTS hit-list caches), aggregate deduplicated by accession so
reruns never double-count.

Writes ``data/cache/form_ipo_aggregate.parquet`` (gitignored, regenerable);
``scripts/export_terminal_data.py`` reads it into the tracked web payload.

Usage::

    uv run python scripts/form_ipo_fetch.py
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pandas as pd

from aionis.ingest.form_ipo import fetch_ipo_filings

# Fixed window anchor: ~120 days of registration/pricing activity. END rolls
# with today; START stays fixed (window only grows, mirroring form8k_fetch).
START = "2026-04-25"
END = date.today().isoformat()
OUT = Path("data/cache/form_ipo_aggregate.parquet")


def main() -> int:
    print(f"[form-ipo-fetch] window {START}..{END}", flush=True)
    running = pd.read_parquet(OUT) if OUT.exists() else None
    seeded = running is not None and not running.empty
    if seeded:
        print(f"[form-ipo-fetch] seeded aggregate: {len(running)} filings", flush=True)

    df = fetch_ipo_filings(start=START, end=END)
    if df.empty:
        # INV-05 (2026-12-10 hidden-invariants ops audit; 2026-12-11 r2
        # re-scan coverage gap — this fetcher was outside the F1a eight):
        # with a seeded aggregate (prior runs proved this window serves
        # filings) a ZERO-row result over a non-degenerate window is the
        # EFTS freeze/outage signature (2024-12-17 precedent; form13f_dir's
        # "0 filers -> exit 1" twin), NOT a legitimate no-data day — the
        # fixed-anchor window only grows, so its prior filings cannot
        # legitimately disappear. Exit nonzero so the lane records a
        # soft-fail; the existing parquet is retained. Without a seed (first
        # run, e.g. a genuinely quiet IPO stretch) or over a degenerate
        # window (START > END), 0 rows keeps the graceful skip (exit 0) —
        # never a false positive; a normal rerun that dedups to 0 NEW
        # filings also stays exit 0. (The lane's 10m step cap concern is a
        # separate nightly-lane observation item — deliberately NOT touched
        # here; this batch adds the exit criteria only.)
        if seeded and START <= END:
            print(
                f"[form-ipo-fetch] TOTAL-FAILURE: 0 filings for the whole "
                f"window {START}..{END} while the seeded aggregate holds "
                f"{len(running)} filings from prior runs — EFTS outage or "
                "freeze (the window only grows; its prior filings cannot "
                "legitimately vanish). Exiting nonzero so the lane records "
                f"a soft-fail; the existing {OUT.name} is retained.",
                file=sys.stderr,
                flush=True,
            )
            return 1
        print("[form-ipo-fetch] 0 filings (graceful skip; nothing written)", flush=True)
        return 0
    by_status = df["status"].value_counts().to_dict()
    print(f"[form-ipo-fetch] fetched: {len(df)} filings {by_status}", flush=True)

    if seeded:
        # Keep rows from older windows whose fixed anchor predates this run's
        # START (defensive — START is fixed, so this is normally a no-op merge).
        df = pd.concat([running, df], ignore_index=True)
    df = (
        df.drop_duplicates(subset=["accession"], keep="last")
        .sort_values("filed_date", ascending=False)
        .reset_index(drop=True)
    )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT, index=False)
    by_status = df["status"].value_counts().to_dict()
    print(
        f"[form-ipo-fetch] final: {len(df)} filings across "
        f"{df['issuer_cik'].nunique()} issuers {by_status} -> {OUT}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # one-line honest attribution (INV-05)
        print(
            f"[form-ipo-fetch] FAIL: {type(e).__name__}: {e}",
            file=sys.stderr,
            flush=True,
        )
        raise SystemExit(1) from e
