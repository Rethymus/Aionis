"""CFTC Commitments of Traders (COT) fetch — display-only alt-data.

Free, no-API, US-government public domain. Weekly (Fri), historically archived
and NOT revised (each week is an immutable snapshot — cleanest possible PIT
surface, strictly better than ALFRED). Reuses the MIT-licensed ``cot_reports``
library for download + parsing (no hand-rolled COT column mapping).

Computes, per key futures market, the net non-commercial (speculator) positioning
= Long - Short contracts, plus a trailing 52-week crowding z-score. Writes
``data/cache/cot_aggregate.parquet`` (gitignored, regenerable); ``export_cot`` in
``export_terminal_data.py`` reads it into the tracked web payload.

Usage::

    uv run python scripts/cot_fetch.py
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pandas as pd
from cot_reports import cot_year

# Each market maps to one or more exact CFTC "Market and Exchange Names"
# (legacy futures-only). The CFTC renamed several equity + copper contracts
# around 2022, so both the pre-2022 and 2022+ variants are listed and their
# rows unioned (then de-duplicated by date) to recover full 2016→today history.
MARKETS: dict[str, tuple[str, ...]] = {
    "S&P 500": (
        "E-MINI S&P 500 STOCK INDEX - CHICAGO MERCANTILE EXCHANGE",  # pre-2022
        "E-MINI S&P 500 - CHICAGO MERCANTILE EXCHANGE",              # 2022+
    ),
    "Nasdaq 100": ("NASDAQ-100 Consolidated - CHICAGO MERCANTILE EXCHANGE",),
    "Russell 2000": (
        "RUSSELL 2000 MINI INDEX FUTURE - ICE FUTURES U.S.",         # 2016–mid-2017 (ICE)
        "E-MINI RUSSELL 2000 INDEX - CHICAGO MERCANTILE EXCHANGE",   # mid-2017–2021 (CME)
        "RUSSELL E-MINI - CHICAGO MERCANTILE EXCHANGE",              # 2022+ (CME renamed)
    ),
    "VIX": ("VIX FUTURES - CBOE FUTURES EXCHANGE",),
    "WTI Crude": ("CRUDE OIL, LIGHT SWEET-WTI - ICE FUTURES EUROPE",),
    "Gold": ("GOLD - COMMODITY EXCHANGE INC.",),
    "Silver": ("SILVER - COMMODITY EXCHANGE INC.",),
    "Copper": (
        "COPPER-GRADE #1 - COMMODITY EXCHANGE INC.",  # pre-2022
        "COPPER- #1 - COMMODITY EXCHANGE INC.",       # 2022+
    ),
    "Euro FX": ("EURO FX - CHICAGO MERCANTILE EXCHANGE",),
    "Japanese Yen": ("JAPANESE YEN - CHICAGO MERCANTILE EXCHANGE",),
}
# Historical years 2016-2025 are immutable/frozen once cached in OUT.
# Incremental runs only fetch the current year (and skip entirely on non-Friday
# days when current-year rows are already present in OUT).
FROZEN_HISTORY_END = 2025
YEARS: tuple[int, ...] = tuple(range(2016, 2027))
LONG_C = "Noncommercial Positions-Long (All)"
SHORT_C = "Noncommercial Positions-Short (All)"
DATE_C = "As of Date in Form YYYY-MM-DD"
NAME_C = "Market and Exchange Names"
TRAIL = 52  # weeks for the crowding z-score window
OUT = Path("data/cache/cot_aggregate.parquet")


def main() -> int:
    today = date.today()
    current_year = today.year
    has_current_year = False
    if OUT.exists():
        try:
            existing_dates = pd.to_datetime(
                pd.read_parquet(OUT, columns=["date"])["date"]
            )
            has_current_year = bool((existing_dates.dt.year == current_year).any())
        except Exception:  # noqa: BLE001 — unreadable cache falls through to fetch
            has_current_year = False

    # CFTC releases weekly COT on Fridays (weekday == 4). When current-year
    # rows already exist in OUT and today is not Friday, skip the network fetch.
    if has_current_year and today.weekday() != 4:
        print(
            f"[cot] skip: {today.isoformat()} is not Friday and {current_year} "
            f"data already cached in {OUT}",
            flush=True,
        )
        return 0

    # Freeze 2016-2025 when OUT already exists: only fetch the current year.
    target_years: tuple[int, ...] = (
        (current_year,) if OUT.exists() else YEARS
    )

    # Fetch per-year, resiliently: cftc.gov historical zips occasionally time out
    # (transient). Skip a failed year and use what's available rather than aborting.
    frames: list[pd.DataFrame] = []
    n_year_fail = 0
    for y in target_years:
        try:
            frames.append(cot_year(y, cot_report_type="legacy_fut"))
        except Exception as exc:  # noqa: BLE001 — a flaky source year must not abort the batch
            n_year_fail += 1
            print(f"[cot] year {y} fetch failed ({type(exc).__name__}), skipping", flush=True)
    # INV-05 (2026-12-10 hidden-invariants ops audit): every attempted source
    # year hard-failing is a TOTAL fetch failure (upstream outage/silent
    # migration), not a per-year honest skip — exit nonzero so the lane
    # records a soft-fail instead of silently keeping a stale panel.
    if n_year_fail == len(target_years):
        print(
            f"[cot] TOTAL-FAILURE: 0/{len(target_years)} source year(s) "
            f"fetched from cftc.gov ({n_year_fail} failed) — upstream outage "
            "or silent migration. Exiting nonzero so the lane records a "
            "soft-fail; the existing parquet is retained.",
            file=sys.stderr,
            flush=True,
        )
        return 1
    if not frames:
        # Years were reachable but served zero rows (e.g. the first days of a
        # new calendar year, before CFTC's first release) — a legitimate
        # "no data served yet" day, NOT a failure: keep exit 0 with a loud log.
        print(
            "[cot] no years fetched (source reachable, 0 rows served); "
            "nothing written — keeping prior cache",
            flush=True,
        )
        return 0
    df = pd.concat(frames, ignore_index=True)
    if df.empty:
        # Reachable year(s) served empty table(s) — same legitimate
        # "no data served yet" day as above (early calendar year), NOT a
        # failure: keep exit 0 with a loud log.
        print(
            "[cot] fetched rows total 0 (source reachable, 0 rows served); "
            "nothing written — keeping prior cache",
            flush=True,
        )
        return 0
    df[DATE_C] = pd.to_datetime(df[DATE_C])

    out_frames: list[pd.DataFrame] = []
    for label, exact_names in MARKETS.items():
        sub = (
            df[df[NAME_C].astype(str).str.strip().str.upper().isin(
                [n.upper() for n in exact_names]
            )].sort_values(DATE_C)
        )
        if sub.empty:
            print(f"[cot] MISS: {label} — no variant name found, skipping", flush=True)
            continue
        sub = sub[[DATE_C, LONG_C, SHORT_C]].dropna().copy()
        # The pre/post-2022 rename overlaps a few transition weeks: keep one
        # row per date (the values are near-identical across variants).
        sub = sub.drop_duplicates(subset=[DATE_C], keep="last")
        sub["net"] = sub[LONG_C].astype(int) - sub[SHORT_C].astype(int)
        roll_mean = sub["net"].rolling(TRAIL, min_periods=20).mean()
        roll_std = sub["net"].rolling(TRAIL, min_periods=20).std()
        sub["zscore"] = (sub["net"] - roll_mean) / roll_std.replace(0, pd.NA)
        sub["market"] = label
        out_frames.append(
            sub[[DATE_C, "market", "net", "zscore", LONG_C, SHORT_C]].rename(
                columns={DATE_C: "date", LONG_C: "long", SHORT_C: "short"}
            )
        )
        latest_z = sub["zscore"].iloc[-1]
        print(
            f"[cot] {label}: {len(sub)} wks | latest net={int(sub['net'].iloc[-1]):+d} "
            f"z={latest_z:+.2f}",
            flush=True,
        )

    # cot_year writes ./annual.txt to cwd — clean up (avoid repo litter).
    Path("annual.txt").unlink(missing_ok=True)

    if not out_frames:
        # Rows arrived but NO market name matched — the CFTC renamed/rebuilt
        # its contract names again (2022 precedent in MARKETS). That is a
        # parse-level total failure (the 2026-12-10 INV-05 audit): exit
        # nonzero so the lane records a soft-fail instead of silently
        # freezing every market at its last cached week.
        print(
            f"[cot] TOTAL-FAILURE: 0/{len(MARKETS)} markets matched the "
            "fetched rows — CFTC schema/name drift. Exiting nonzero so the "
            "lane records a soft-fail; the existing parquet is retained.",
            file=sys.stderr,
            flush=True,
        )
        return 1
    out = pd.concat(out_frames, ignore_index=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    # Monotonic merge: cftc.gov is intermittently unstable (per-year timeouts),
    # so a fresh run may fetch fewer years than a prior one. Union this run with
    # any existing parquet, de-duplicating by (date, market) and KEEPING the
    # existing row on overlap — so a run can only ADD dates, never lose them.
    if OUT.exists():
        prev = pd.read_parquet(OUT)
        prev["date"] = pd.to_datetime(prev["date"])
        keep = ["date", "market", "net", "zscore", "long", "short"]
        cols = [c for c in keep if c in prev.columns]
        out = (
            pd.concat([prev[cols], out[cols]], ignore_index=True)
            .drop_duplicates(subset=["date", "market"], keep="first")
            .sort_values(["market", "date"])
            .reset_index(drop=True)
        )
    out.to_parquet(OUT, index=False)
    print(
        f"[cot] wrote {len(out)} rows across {out['market'].nunique()} markets to {OUT}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # one-line honest attribution (INV-05)
        print(
            f"[cot] FAIL: {type(e).__name__}: {e}",
            file=sys.stderr,
            flush=True,
        )
        raise SystemExit(1) from e
