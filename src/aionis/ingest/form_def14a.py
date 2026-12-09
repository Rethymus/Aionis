"""US DEF 14A proxy-statement filings via EDGAR full-text search (efts).

Board/executive governance stream for the terminal's /executives page — the
definitive proxy statement (股东大会代理委托书) carries directors, executive
compensation, and beneficial-ownership tables. Whole-market FORM-LEVEL query,
the identical no-CIK pattern as :mod:`aionis.ingest.form_ipo` /
:mod:`aionis.ingest.form_d`.

VERIFIED efts query (2026-08-23 live probe; do not re-derive)::

    https://efts.sec.gov/LATEST/search-index?q=&forms=DEF%2014A
        &dateRange=custom&startdt={start}&enddt={end}&from={n}

  * ``forms=DEF%2014A`` (root form, space URL-encoded per form_ipo): **1,387
    hits over the 120-day window 2026-04-25..2026-08-23** — far under EFTS's
    10,000 cap (no split triggered today). Every sampled hit (pages at
    ``from=0`` and ``from=700``) carries ``form == "DEF 14A"`` with
    ``root_forms == ["DEF 14A"]``; ``display_symbols`` is null — the ticker
    is parsed from ``display_names`` (public filers usually carry one).
  * A DIRECT ``forms=DEF 14A/A`` query returned **0 hits** for the window:
    proxy amendments are in practice filed as **DEFA14A** (additional proxy
    soliciting material — a SEPARATE root form, 2,278 hits in the window,
    out of v1 scope, disclosed). The status map keeps the ``DEF 14A/A`` ->
    ``amendment`` arm as defense-in-depth (same as form_d's D/A arm) in case
    a future window carries one.
  * The fetch window's fixed anchor only grows forward, so within a year it
    rolls into the next Jan-Apr proxy season (DEF 14A volume is strongly
    seasonal — off-season ~12/day vs peak multiples of that). B2's immutable
    single-DAY shards (``efts_def14a_{YYYY-MM-DD}.json``; unclosed day never
    cached; retired ``{start}_{end}`` window files never re-read — see
    :mod:`aionis.ingest.efts_day_cache`) keep every day an order of magnitude
    under EFTS's 10,000 cap, so the former window cap-split recursion is gone.

STATUS DERIVATION (v1, filing-stream level): ``DEF 14A`` -> ``new`` (a new
definitive proxy statement, 新申报); ``DEF 14A/A`` -> ``amendment`` (修正 — a
new accession, the same immutable-amendment discipline as D/A and 8-K/A).

HONEST v1 LIMITS (disclosed, never papered over): director/executive NAMES,
compensation, and ownership live INSIDE the proxy statement's primary HTML
document (thousands of lines per filing); v1 does not fetch or parse them at
full-window scale (resolving + parsing one primary document per filing would
cost ~1,400 extra requests for the window). Each row links the filing's EDGAR
index page instead. v0.2 (2026-08-23) ships the BOUNDED person-level lane for
the panel's newest ~150 filings via :mod:`aionis.ingest.def14a_persons`
(conservative tiered parsing, honest nulls; the full-window deferral above
still holds for the stream panel).

7-gate: SEC EDGAR public domain (17 U.S.C. §105) — G1✓; PIT via
``file_date`` — G2✓; immutable (amendments are NEW accessions) — G3✓;
exploratory display-only — G5✓; polite >=2s host spacing (shared
HttpRequestPolicy, no explicit page sleeps) + idempotent per-day shard
caches — G7✓. See ``docs/data-intake-edgar-def14a.md``.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from aionis.ingest.efts_day_cache import day_is_closed, day_shard_path, day_shards
from aionis.ingest.form4_efts import _cache_dir, _get_json
from aionis.ingest.form_ipo import _filing_index_url, _issuer_cik, _parse_company, parse_ticker

_EFTS_URL = "https://efts.sec.gov/LATEST/search-index"
_PAGE_SIZE = 100

_ROOT_FORM = "DEF 14A"  # space URL-encoded below (form_ipo pattern)


def _efts_url(start: str, end: str, from_: int) -> str:
    """One efts page URL for the FORM-LEVEL (whole-market) DEF 14A query.

    ``forms`` uses the root form with the space URL-encoded (form_ipo's
    ``root_form.replace(' ', '%20')`` pattern). Exposed for tests. Under the
    B2 day-shard layout ``start == end`` (one immutable day per query)."""
    return (
        f"{_EFTS_URL}?q=&forms={_ROOT_FORM.replace(' ', '%20')}"
        f"&dateRange=custom&startdt={start}&enddt={end}&from={from_}"
    )


def _fetch_day_hits(
    day: str, cache_dir: Path | None = None,
) -> list[dict]:
    """Every ``_source`` for DEF 14A-family filings filed ON ``day`` — one
    immutable single-day shard (B2), paginated.

    Cache file ``efts_def14a_{YYYY-MM-DD}.json``, written ONLY for closed
    days (the unclosed day keeps receiving filings). The retired sliding-
    window files (``efts_def14a_{start}_{end}.json``) are deprecated and
    never re-read (:mod:`aionis.ingest.efts_day_cache`). Page spacing is the
    shared host-scoped ``HttpRequestPolicy`` (>=2.0s) — no explicit sleep is
    stacked on top of it anymore. A proxy-season day (measured ~12/day
    off-season) cannot approach EFTS's 10,000 cap at DAY granularity, so the
    former window cap-split recursion is gone."""
    fp: Path | None = None
    if day_is_closed(day):
        fp = day_shard_path("efts_def14a", day, _cache_dir(cache_dir))
        if fp.exists():
            return json.loads(fp.read_text())
    out: list[dict] = []
    from_ = 0
    total = 0
    while True:
        data = _get_json(_efts_url(day, day, from_))
        hits = data.get("hits", {})
        batch = [h.get("_source", {}) for h in hits.get("hits", [])]
        if not total:
            total_node = hits.get("total", 0)
            total = (
                total_node.get("value", 0)
                if isinstance(total_node, dict)
                else int(total_node or 0)
            )
        out.extend(batch)
        if len(batch) < _PAGE_SIZE or len(out) >= total:
            break
        from_ += _PAGE_SIZE
    if fp is not None:
        fp.write_text(json.dumps(out))
    return out


def fetch_def14a_window(
    start: str, end: str, cache_dir: Path | None = None,
) -> list[dict]:
    """Full hit list for [start, end] as the union of immutable day shards."""
    hits: list[dict] = []
    for day in day_shards(start, end):
        hits.extend(_fetch_day_hits(day, cache_dir))
    return hits


def def14a_status(form: str) -> str:
    """Filing-level status from the (immutable) form type: DEF 14A -> new,
    DEF 14A/A -> amendment; anything else -> "" (dropped, defense-in-depth)."""
    f = str(form).strip().upper()
    if f == "DEF 14A":
        return "new"
    if f == "DEF 14A/A":
        return "amendment"
    return ""


def fetch_form_def14a_filings(
    *, start: str, end: str, cache_dir: Path | None = None,
) -> pd.DataFrame:
    """All DEF 14A-family filings (whole market) filed in [start, end].

    Rows are per-ACCESSION (an amendment is a new row), deduplicated across
    pages and split halves. Returns ``[issuer_cik, company, ticker,
    filed_date, form, status, accession, doc_url]`` sorted by ``filed_date``
    descending. ``ticker`` is empty when the display name carries none
    (honest, never guessed). PIT anchor is ``filed_date`` (immutable)."""
    rows: list[dict] = []
    seen: set[str] = set()
    for s in fetch_def14a_window(start, end, cache_dir):
        d = str(s.get("file_date", ""))
        accession = str(s.get("adsh", ""))
        if not d or not accession or not (start <= d <= end):
            continue
        if accession in seen:
            continue
        seen.add(accession)
        cik = _issuer_cik(s)
        rows.append({
            "issuer_cik": cik,
            "company": _parse_company(s.get("display_names")),
            "ticker": parse_ticker(s.get("display_names")),
            "filed_date": d,
            "form": str(s.get("form", "")),
            "status": def14a_status(s.get("form", "")),
            "accession": accession,
            "doc_url": _filing_index_url(cik, accession) if cik else "",
        })
    df = pd.DataFrame(
        rows,
        columns=[
            "issuer_cik", "company", "ticker", "filed_date",
            "form", "status", "accession", "doc_url",
        ],
    )
    if df.empty:
        return df
    return df.sort_values("filed_date", ascending=False).reset_index(drop=True)
