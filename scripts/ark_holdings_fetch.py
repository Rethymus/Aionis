"""Bounded daily fetch of ARK Invest's 8 ETF holdings CSVs (official, free).

Thin runner over ``aionis.ingest.ark_holdings`` (parse + polite fetch live
there so the exporter reuses the same parser — the cache and the tracked
JSON can never disagree on row semantics). 8 polite GETs per run (≥2s
spacing); output is idempotent per fund+date:
``data/cache/ark_holdings/<TICK>_<YYYYMMDD>.csv`` (gitignored). ARK keeps
no CSV history — each run appends one dated snapshot; the cache IS the
time series. Display lane ONLY.

Usage::

    uv run python scripts/ark_holdings_fetch.py
"""
from __future__ import annotations

import sys
from pathlib import Path

from aionis.ingest.ark_holdings import FUND_CSV_URLS, fetch_all

OUT_DIR = Path("data/cache/ark_holdings")


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fetched = fetch_all()
    summary: list[str] = []
    total_skipped = 0
    n_fail = 0
    for tick, res in fetched.items():
        if "error" in res:
            n_fail += 1
            summary.append(f"{tick}: FAIL {res['error']}")
            continue
        fp = OUT_DIR / f"{tick}_{res['as_of'].replace('-', '')}.csv"
        fp.write_text(res["text"], encoding="utf-8")
        total_skipped += res["skipped"]
        summary.append(
            f"{tick}: {len(res['rows'])} positions @ {res['as_of']} "
            f"({res['skipped']} skipped) -> {fp.name}"
        )
    print("[ark-fetch] " + " | ".join(summary), flush=True)
    n_ok = len(fetched) - n_fail
    print(
        f"[ark-fetch] done: {n_ok}/{len(FUND_CSV_URLS)} funds refreshed "
        f"({total_skipped} rows skipped: disclaimer footer / no-ticker / CASHX; "
        "honest per-fund failures listed above)",
        flush=True,
    )
    # INV-05 (2026-12-10 hidden-invariants ops audit): a 0/N refresh used to
    # exit 0 and stay invisible to the lane. A TOTAL refresh failure (all
    # funds errored — no dated snapshot landed for any fund) is not a
    # per-fund honest skip: exit nonzero so the lane records a soft-fail.
    # Partial success keeps exit 0 (per-fund honesty unchanged).
    if n_fail and n_ok == 0:
        print(
            f"[ark-fetch] TOTAL-FAILURE: 0/{len(FUND_CSV_URLS)} funds "
            f"refreshed ({n_fail} fund fetch(es) failed — upstream outage or "
            "silent migration). Exiting nonzero so the lane records a "
            "soft-fail; existing dated snapshots are retained.",
            file=sys.stderr,
            flush=True,
        )
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # one-line honest attribution (INV-05)
        print(
            f"[ark-fetch] FAIL: {type(e).__name__}: {e}",
            file=sys.stderr,
            flush=True,
        )
        raise SystemExit(1) from e
