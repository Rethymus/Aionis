"""Bounded US DEF 14A proxy-statement fetch (display-only, exploratory).

Whole-market EDGAR EFTS form-level query (``forms=DEF%2014A``) over a fixed
window anchored at 2026-04-25 (the same ~120-day anchor as form_ipo; the
window only grows, END rolls with today). First live probe (2026-08-23):
1,387 filings in the window — ~14 polite EFTS page requests (>=2.1s spacing
between pages, idempotent per-window caches; reruns make zero HTTP). The
window's growing anchor will eventually roll into proxy season and approach
EFTS's 10,000-hit cap, so the ingest reuses form13f_dir's adaptive cap-split
(not triggered today).

Writes ``data/cache/form_def14a_aggregate.parquet`` (gitignored,
regenerable); ``scripts/export_terminal_data.py`` reads it into the tracked
web payload.

Usage::

    uv run python scripts/def14a_fetch.py
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pandas as pd

from aionis.ingest.form_def14a import fetch_form_def14a_filings

# Fixed window anchor (~120 days, mirroring form_ipo/form8k): START stays
# fixed (window only grows), END rolls with today.
START = "2026-04-25"
END = date.today().isoformat()
OUT = Path("data/cache/form_def14a_aggregate.parquet")


def main() -> int:
    print(f"[def14a-fetch] window {START}..{END}", flush=True)
    running = pd.read_parquet(OUT) if OUT.exists() else None
    seeded = running is not None and not running.empty
    if seeded:
        print(f"[def14a-fetch] seeded aggregate: {len(running)} filings", flush=True)

    df = fetch_form_def14a_filings(start=START, end=END)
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
        # run, e.g. the off-season ~12/day lull) or over a degenerate window
        # (START > END), 0 rows keeps the graceful skip (exit 0) — never a
        # false positive; a normal rerun that dedups to 0 NEW filings also
        # stays exit 0.
        if seeded and START <= END:
            print(
                f"[def14a-fetch] TOTAL-FAILURE: 0 filings for the whole "
                f"window {START}..{END} while the seeded aggregate holds "
                f"{len(running)} filings from prior runs — EFTS outage or "
                "freeze (the window only grows; its prior filings cannot "
                "legitimately vanish). Exiting nonzero so the lane records "
                f"a soft-fail; the existing {OUT.name} is retained.",
                file=sys.stderr,
                flush=True,
            )
            return 1
        print("[def14a-fetch] 0 filings (graceful skip; nothing written)", flush=True)
        return 0
    by_form = df["form"].value_counts().to_dict()
    print(f"[def14a-fetch] fetched: {len(df)} filings {by_form}", flush=True)

    if seeded:
        df = pd.concat([running, df], ignore_index=True)
    df = (
        df.drop_duplicates(subset=["accession"], keep="last")
        .sort_values("filed_date", ascending=False)
        .reset_index(drop=True)
    )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT, index=False)
    by_form = df["form"].value_counts().to_dict()
    print(
        f"[def14a-fetch] final: {len(df)} filings across "
        f"{df['issuer_cik'].nunique()} issuers {by_form} -> {OUT}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # one-line honest attribution (INV-05)
        print(
            f"[def14a-fetch] FAIL: {type(e).__name__}: {e}",
            file=sys.stderr,
            flush=True,
        )
        raise SystemExit(1) from e
