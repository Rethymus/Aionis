"""Bounded US Form D exempt-offering fetch (display-only, exploratory).

Whole-market EDGAR EFTS form-level query over a ROLLING ~30-day window. The
first probe (2026-08-23) requested 90 days and hit EFTS's hard cap: exactly
10,000 hits served = only the newest 41 days (~244 notices/day; the older
month of the request silently truncated by the cap). A 30-day query (~7,300
filings) fits under the cap with headroom, so the fetch queries the newest
30 days each run and the parquet AGGREGATE accumulates (dedup by accession
— the same accumulating-recent-stream pattern as stakes13g; the 10,000
rows from today's capped 90-day probe seed the aggregate's older days).

~30 polite EFTS pages per run (>=2s host spacing), idempotent per-window
caches. Writes ``data/cache/form_d_aggregate.parquet`` (gitignored,
regenerable); ``scripts/export_terminal_data.py`` reads it into the tracked
web payload.

Usage::

    uv run python scripts/form_d_fetch.py
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from aionis.ingest.form_d import fetch_form_d_filings

# Rolling window: EFTS serves at most 10,000 hits per query; ~244 Form D
# notices/day means a 30-day window (~7,300) fits with headroom. The
# AGGREGATE below accumulates across runs (the panel's window spans
# everything ever fetched, deduped by accession).
_WINDOW_DAYS = 30
START = (date.today() - timedelta(days=_WINDOW_DAYS)).isoformat()
END = date.today().isoformat()
OUT = Path("data/cache/form_d_aggregate.parquet")


def main() -> int:
    print(f"[form-d-fetch] window {START}..{END}", flush=True)
    running = pd.read_parquet(OUT) if OUT.exists() else None
    seeded = running is not None and not running.empty
    if seeded:
        print(f"[form-d-fetch] seeded aggregate: {len(running)} filings", flush=True)

    df = fetch_form_d_filings(start=START, end=END)
    if df.empty:
        # INV-05 (2026-12-10 hidden-invariants ops audit; 2026-12-11 r2
        # re-scan coverage gap — this fetcher was outside the F1a eight):
        # with a seeded aggregate (prior runs proved this window serves
        # filings) a ZERO-row result over a non-degenerate window is the
        # EFTS freeze/outage signature (2024-12-17 precedent; form13f_dir's
        # "0 filers -> exit 1" twin), NOT a legitimate no-data day — ~244
        # Form D notices/day means a rolling 30-day window cannot
        # legitimately serve 0 rows once it has served filings before.
        # Exit nonzero so the lane records a soft-fail; the existing
        # parquet is retained. Without a seed (first run — e.g. a year-end
        # low-filing stretch) or over a degenerate window (START > END),
        # 0 rows keeps the graceful skip (exit 0) — never a false positive;
        # a normal rerun that dedups to 0 NEW filings also stays exit 0.
        if seeded and START <= END:
            print(
                f"[form-d-fetch] TOTAL-FAILURE: 0 filings for the whole "
                f"window {START}..{END} while the seeded aggregate holds "
                f"{len(running)} filings from prior runs — EFTS outage or "
                "freeze (a 30-day window at ~244 notices/day cannot "
                "legitimately serve 0). Exiting nonzero so the lane records "
                f"a soft-fail; the existing {OUT.name} is retained.",
                file=sys.stderr,
                flush=True,
            )
            return 1
        print("[form-d-fetch] 0 filings (graceful skip; nothing written)", flush=True)
        return 0
    by_form = df["form"].value_counts().to_dict()
    print(f"[form-d-fetch] fetched: {len(df)} filings {by_form}", flush=True)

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
        f"[form-d-fetch] final: {len(df)} filings across "
        f"{df['issuer_cik'].nunique()} issuers {by_form} -> {OUT}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # one-line honest attribution (INV-05)
        print(
            f"[form-d-fetch] FAIL: {type(e).__name__}: {e}",
            file=sys.stderr,
            flush=True,
        )
        raise SystemExit(1) from e
