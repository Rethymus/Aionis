"""Theme-ETF daily holdings — issuer-official CSV ingest (display-only).

Ten thematic ETFs across two issuers, both publishing their FULL daily
holdings as free official files on their own sites (no key, no login):

- **iShares / BlackRock** — one stable direct CSV endpoint per product page
  (``.../<product-id>/<slug>/latest-holdings.csv``; endpoint verified live
  2026-08-23 by downloading each file). Column order differs slightly per
  fund (ICLN carries an extra ``Type`` column), so rows are parsed BY NAME,
  never by position.
- **Global X (Mirae Asset)** — DATED full-holdings CSVs on the issuer's
  static file host: ``assets.globalxetfs.com/funds/holdings/<slug>_
  full-holdings_YYYYMMDD.csv`` with slug = lowercase ticker. On 2026-10-14
  Global X migrated its site from server-rendered WordPress to Next.js on
  Vercel (plus a bot-checkpoint defense) and fund pages stopped embedding
  the CSV href, so the ingest NO LONGER scrapes the www page: it probes the
  still-live dated asset URLs newest-first (US/Eastern today, at most 6
  calendar days back) and reuses the winning probe's response (probe = the
  fetch). A 404 means "no file published that day yet" and steps back one
  day; exhausting all candidates is an honest per-fund failure, never a
  silent gap. The DATA always comes from Global X's own file host.
  (Discovery history: pre-2026-10-14 the href was scraped from each fund
  page's HTML — see ``docs/data-intake-etf-holdings.md``.)

Selection honesty: candidates WITHOUT a reachable free official file were
dropped and recorded in ``docs/data-intake-etf-holdings.md`` (Amplify BLOK
JS-only holdings table; Invesco's redesigned SPA; VanEck unreachable;
First Trust unreachable; SPDR XLS-only with no openpyxl in the pinned
venv). Both issuers keep no CSV history — callers persist every dated
snapshot they fetch. Display lane ONLY: nothing here may feed any research
pipeline (anti-leakage constraint on live/current data).
"""
from __future__ import annotations

import csv
import re
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import requests

from aionis.ingest._url_guard import assert_safe_url
from aionis.ingest.http_policy import (
    HttpRequestPolicy,
    HTTPStatusError,
    RetryPolicy,
)

# SSRF guard pass-1 close: the hosts this module can request — iShares pinned
# latest-holdings CSVs and Global X dated full-holdings CSVs on the assets
# file host. www.globalxetfs.com is no longer requested since the 2026-10-14
# Next.js/Vercel migration (probe = the assets URL directly) but stays
# allowlisted for now (see docs/data-intake-etf-holdings.md).
ALLOWED_HOSTS = frozenset(
    {"www.ishares.com", "www.globalxetfs.com", "assets.globalxetfs.com"}
)

# Each entry: issuer + official fund name (for display), a parser tag, and
# either a direct file URL (iShares) or the file-host slug = lowercase
# ticker whose dated CSV _resolve_file probes (Global X). Verified live
# 2026-08-23 (iShares endpoints, Global X hrefs); Global X slugs re-verified
# 2026-12-10 after the WordPress→Next.js migration.
FUND_DEFS: dict[str, dict[str, str]] = {
    # --- iShares (BlackRock): stable direct latest-holdings.csv -----------
    "SOXX": {
        "issuer": "iShares (BlackRock)",
        "fund": "iShares Semiconductor ETF",
        "url": "https://www.ishares.com/us/products/239705/ishares-semiconductor-etf/latest-holdings.csv",
        "parser": "ishares",
    },
    "ICLN": {
        "issuer": "iShares (BlackRock)",
        "fund": "iShares Global Clean Energy ETF",
        "url": "https://www.ishares.com/us/products/239738/ishares-global-clean-energy-etf/latest-holdings.csv",
        "parser": "ishares",
    },
    "ARTY": {
        "issuer": "iShares (BlackRock)",
        "fund": "iShares Future AI & Tech ETF",
        "url": "https://www.ishares.com/us/products/297905/ishares-future-ai-tech-etf/latest-holdings.csv",
        "parser": "ishares",
    },
    "BAI": {
        "issuer": "iShares (BlackRock)",
        "fund": "iShares A.I. Innovation and Tech Active ETF",
        "url": "https://www.ishares.com/us/products/339081/ishares-a-i-innovation-and-tech-active-etf/latest-holdings.csv",
        "parser": "ishares",
    },
    # --- Global X (Mirae Asset): dated CSV on the assets file host; slug =
    # lowercase ticker (probed newest-first by _resolve_file) ---------------
    "AIQ": {
        "issuer": "Global X (Mirae Asset)",
        "fund": "Global X Artificial Intelligence & Technology ETF",
        "slug": "aiq",
        "parser": "globalx",
    },
    "CLOU": {
        "issuer": "Global X (Mirae Asset)",
        "fund": "Global X Cloud Computing ETF",
        "slug": "clou",
        "parser": "globalx",
    },
    "BKCH": {
        "issuer": "Global X (Mirae Asset)",
        "fund": "Global X Blockchain ETF",
        "slug": "bkch",
        "parser": "globalx",
    },
    "LIT": {
        "issuer": "Global X (Mirae Asset)",
        "fund": "Global X Lithium & Battery Tech ETF",
        "slug": "lit",
        "parser": "globalx",
    },
    "BOTZ": {
        "issuer": "Global X (Mirae Asset)",
        "fund": "Global X Robotics & Artificial Intelligence ETF",
        "slug": "botz",
        "parser": "globalx",
    },
    "BUG": {
        "issuer": "Global X (Mirae Asset)",
        "fund": "Global X Cybersecurity ETF",
        "slug": "bug",
        "parser": "globalx",
    },
}

# Host spacing (>=2s per host) is enforced by the shared HttpRequestPolicy.
_POLICY = HttpRequestPolicy(retry_exceptions=(requests.RequestException,))
# iShares 403s non-browser user agents — use the UA the endpoints were
# verified with, plus the Aionis contact suffix.
_UA = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0 Safari/537.36 "
        "Aionis-Research/1.0 (educational; contact via repo)"
    )
}
_GX_CSV_RE = re.compile(
    r"https://assets\.globalxetfs\.com/funds/holdings/[a-z0-9-]+_full-holdings_\d{8}\.csv"
)
_GX_CSV_URL = (
    "https://assets.globalxetfs.com/funds/holdings/{slug}_full-holdings_{yyyymmdd}.csv"
)
_GX_TZ = ZoneInfo("America/New_York")  # Global X publishes on US/Eastern days
_GX_MAX_PROBES = 6  # newest-first dated candidates; worst-case GET budget/fund
_ISHARES_ASOF_RE = re.compile(r"Fund Holdings as of,?\s*\"?([A-Za-z]{3} \d{1,2}, \d{4})")
_GX_ASOF_RE = re.compile(r"as of (\d{2}/\d{2}/\d{4})")
_EQUITY = "Equity"


def _gx_candidate_dates(today: date | None = None) -> list[str]:
    """Dated-URL candidates, newest first: ``today`` (US/Eastern) back at
    most ``_GX_MAX_PROBES`` calendar days, as YYYYMMDD strings."""
    d = today or datetime.now(_GX_TZ).date()
    return [(d - timedelta(days=i)).strftime("%Y%m%d") for i in range(_GX_MAX_PROBES)]


def _get(url: str, total_attempts: int = 3) -> requests.Response:
    assert_safe_url(url, ALLOWED_HOSTS)
    retry = RetryPolicy(max_retries=total_attempts - 1, backoff_base=2.0)
    return _POLICY.request(
        url, lambda: requests.get(url, headers=_UA, timeout=30), retry=retry
    )


def _num(value: str | None) -> float:
    """'3,797,569,144.40' / '9.05' / '-0.02' / '' → float (empty → 0.0)."""
    v = (value or "0").replace("$", "").replace(",", "").replace("%", "").strip()
    return float(v) if v else 0.0


def _header_index(lines: list[str], prefix: str) -> int:
    for i, ln in enumerate(lines):
        if ln.startswith(prefix):
            return i
    raise RuntimeError(f"no header row starting with {prefix!r}")


def parse_ishares(text: str) -> tuple[str, list[dict], int]:
    """Parse one iShares latest-holdings CSV → (as-of ISO date, rows, skipped).

    Rows are read BY COLUMN NAME (ICLN carries an extra ``Type`` column vs
    SOXX/ARTY/BAI). Only ``Asset Class == "Equity"`` rows with a ticker are
    kept; futures/cash/FX rows are skipped, honestly counted.
    """
    lines = text.splitlines()
    as_of = ""
    for ln in lines[:8]:
        m = _ISHARES_ASOF_RE.search(ln)
        if m:
            as_of = datetime.strptime(m.group(1), "%b %d, %Y").strftime("%Y-%m-%d")
            break
    if not as_of:
        raise RuntimeError("no 'Fund Holdings as of' date line")
    reader = csv.DictReader(lines[_header_index(lines, "Ticker,") :])
    rows: list[dict] = []
    skipped = 0
    for raw in reader:
        ticker = (raw.get("Ticker") or "").strip()
        if (raw.get("Asset Class") or "").strip() != _EQUITY or not ticker:
            skipped += 1
            continue
        rows.append({
            "ticker": ticker,
            "company": (raw.get("Name") or "").strip(),
            "weight_pct": _num(raw.get("Weight (%)")),
            "market_value": _num(raw.get("Market Value")),
        })
    return as_of, rows, skipped


def parse_globalx(text: str) -> tuple[str, list[dict], int]:
    """Parse one Global X full-holdings CSV → (as-of ISO date, rows, skipped).

    Line 1 = fund name, line 2 = ``Fund Holdings Data as of MM/DD/YYYY``.
    Rows with no ticker are cash / FX / payable bookkeeping rows — skipped
    and counted; positions WITH a ticker (including small futures legs such
    as ``NQU6 Index``) are kept at their official weight, never guessed away.
    """
    lines = text.splitlines()
    as_of = ""
    for ln in lines[:4]:
        m = _GX_ASOF_RE.search(ln)
        if m:
            mm, dd, yy = m.group(1).split("/")
            as_of = f"{yy}-{mm}-{dd}"
            break
    if not as_of:
        raise RuntimeError("no 'Fund Holdings Data as of' date line")
    reader = csv.DictReader(lines[_header_index(lines, "% of Net Assets,") :])
    rows: list[dict] = []
    skipped = 0
    for raw in reader:
        ticker = (raw.get("Ticker") or "").strip()
        if not ticker:
            skipped += 1
            continue
        rows.append({
            "ticker": ticker,
            "company": (raw.get("Name") or "").strip(),
            "weight_pct": _num(raw.get("% of Net Assets")),
            "market_value": _num(raw.get("Market Value ($)")),
        })
    return as_of, rows, skipped


_PARSERS = {"ishares": parse_ishares, "globalx": parse_globalx}


def parse_any(ticker: str, text: str) -> tuple[str, list[dict], int]:
    """Dispatch the issuer parser pinned for ``ticker`` (FUND_DEFS)."""
    return _PARSERS[FUND_DEFS[ticker]["parser"]](text)


def _resolve_file(tick: str, spec: dict[str, str]) -> tuple[str, requests.Response]:
    """Resolve AND fetch one fund's current holdings file, politely.

    iShares: the pinned direct ``latest-holdings.csv`` URL — one GET.
    Global X (dated-URL descent): probe the assets file host newest-first
    (ET today, back at most 6 calendar days); a 404 means that day's file
    is not published yet → try the previous day. The winning response is
    returned as-is, so a fresh publish costs ONE GET (probe = the fetch;
    callers must not re-request the returned URL). Non-404 HTTP failures
    and network errors fail honestly per fund without descending.

    Returns ``(url, response)``.
    """
    if "url" in spec:
        url = spec["url"]
        return url, _get(url)
    slug = spec["slug"]
    tried: list[str] = []
    for yyyymmdd in _gx_candidate_dates():
        url = _GX_CSV_URL.format(slug=slug, yyyymmdd=yyyymmdd)
        if not _GX_CSV_RE.fullmatch(url):  # tripwire: constructed URL must
            raise RuntimeError(f"constructed Global X URL off pinned shape: {url}")
        tried.append(yyyymmdd)
        try:
            return url, _get(url)
        except HTTPStatusError as e:
            if e.status_code == 404:
                continue  # no file for that day yet → previous day
            raise
    raise RuntimeError(
        f"no dated Global X holdings CSV for {tick} (slug={slug!r}) in the "
        f"last {len(tried)} ET day(s) {tried} — if this persists after a "
        "Global X site change, the legacy assets path may have been retired "
        "(see docs/data-intake-etf-holdings.md)"
    )


def fetch_all(sleep_s: float = 2.1) -> dict[str, dict]:
    """Fetch every fund politely (>=2.1s between funds; per-host spacing
    is additionally enforced by HttpRequestPolicy on every request, so the
    Global X descent probes are spaced too). Per-fund fault isolation.

    Returns ``{tick: {"as_of", "rows", "skipped", "text"}}``; failures come
    back as ``{"error": "..."}`` entries so one broken fund never takes the
    other nine down. iShares funds cost one GET; Global X funds cost one
    probe GET on a fresh publish day (worst six across the dated descent).
    """
    out: dict[str, dict] = {}
    first = True
    for tick, spec in FUND_DEFS.items():
        if not first:
            time.sleep(sleep_s)
        first = False
        try:
            _url, r = _resolve_file(tick, spec)
            r.raise_for_status()
            as_of, rows, skipped = parse_any(tick, r.text)
            if not as_of:
                raise RuntimeError("CSV carried no parseable as-of date")
            out[tick] = {"as_of": as_of, "rows": rows, "skipped": skipped, "text": r.text}
        except Exception as e:  # noqa: BLE001 — per-fault isolation, disclosed
            out[tick] = {"error": f"{type(e).__name__}: {e}"}
    return out
